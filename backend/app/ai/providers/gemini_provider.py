import os
import httpx
from typing import List, Dict, Optional
from app.ai.providers.provider import BaseLLMProvider


class GeminiProvider(BaseLLMProvider):
    def __init__(self, model_name: str = "gemini-2.5-flash", api_key: Optional[str] = None):
        raw_model = (model_name or "gemini-2.5-flash").strip().lower().replace(" ", "-")
        if "2.5" in raw_model or "3.5" in raw_model:
            normalized = "gemini-2.5-flash"
        elif "2.0" in raw_model:
            normalized = "gemini-2.0-flash"
        elif "pro" in raw_model:
            normalized = "gemini-2.5-pro"
        elif "flash" in raw_model:
            normalized = "gemini-2.5-flash"
        elif raw_model.startswith("gemini-"):
            normalized = raw_model
        else:
            normalized = "gemini-2.5-flash"

        self.model_name = normalized
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self.embed_model = os.getenv("GEMINI_EMBED_MODEL", "text-embedding-004")

    def embedding_model_name(self) -> Optional[str]:
        return self.embed_model

    async def embed(self, texts: List[str]) -> Optional[List[List[float]]]:
        if not texts:
            return []
        if not self.api_key:
            raise ValueError("Gemini API key not set. Please set GEMINI_API_KEY or GOOGLE_API_KEY in the environment.")
        embed_candidates = [self.embed_model]
        if self.embed_model == "text-embedding-004":
            embed_candidates.append("gemini-embedding-001")

        vectors: List[List[float]] = []
        async with httpx.AsyncClient() as client:
            for i in range(0, len(texts), 64):
                batch = texts[i : i + 64]
                response = None
                for model_id in embed_candidates:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:batchEmbedContents?key={self.api_key}"
                    requests = [
                        {
                            "model": f"models/{model_id}",
                            "content": {"parts": [{"text": t}]},
                        }
                        for t in batch
                    ]
                    response = await client.post(url, json={"requests": requests}, timeout=120.0)
                    if response.status_code != 404:
                        self.embed_model = model_id
                        break
                assert response is not None
                if response.is_error:
                    error_msg = response.text
                    try:
                        error_msg = response.json().get("error", {}).get("message", response.text)
                    except Exception:
                        pass
                    raise ValueError(f"Google Gemini Embedding Error ({response.status_code}): {error_msg}")
                embeddings = response.json().get("embeddings", [])
                vectors.extend(item["values"] for item in embeddings)
        return vectors

    async def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return await self.chat(messages)

    async def chat(self, messages: List[Dict[str, str]]) -> str:
        if not self.api_key:
            raise ValueError("Gemini API key not set. Please set GEMINI_API_KEY or GOOGLE_API_KEY in the environment.")

        system_content = None
        contents = []

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                system_content = content
            else:
                gemini_role = "user" if role == "user" else "model"
                contents.append({
                    "role": gemini_role,
                    "parts": [{"text": content}]
                })

        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 4096,
            }
        }

        if system_content:
            payload["system_instruction"] = {
                "parts": [{"text": system_content}]
            }

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent?key={self.api_key}"

        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, timeout=600.0)
            if response.is_error:
                error_msg = response.text
                try:
                    error_data = response.json()
                    error_msg = error_data.get("error", {}).get("message", response.text)
                except Exception:
                    pass
                raise ValueError(f"Google Gemini API Error ({response.status_code}): {error_msg}")
            data = response.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise RuntimeError("Gemini API returned no candidates.")
            parts = candidates[0].get("content", {}).get("parts", [])
            text_parts = [
                p.get("text", "")
                for p in parts
                if isinstance(p, dict) and p.get("text") and not p.get("thought")
            ]
            if not text_parts:
                text_parts = [
                    p.get("text", "")
                    for p in parts
                    if isinstance(p, dict) and p.get("text")
                ]
            if not text_parts:
                raise RuntimeError("Gemini API response contained no text parts.")
            return "".join(text_parts)
