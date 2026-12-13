import os
import httpx
from typing import List, Dict, Optional
from app.ai.providers.provider import BaseLLMProvider


class OpenAIProvider(BaseLLMProvider):
    def __init__(
        self,
        model_name: str = "gpt-4o-mini",
        api_key: Optional[str] = None,
        embed_model: Optional[str] = None,
    ):
        self.model_name = model_name
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.embed_model = embed_model or os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")

    def embedding_model_name(self) -> Optional[str]:
        return self.embed_model

    async def embed(self, texts: List[str]) -> Optional[List[List[float]]]:
        if not texts:
            return []
        if not self.api_key:
            raise ValueError("OpenAI API key not set. Please set OPENAI_API_KEY in the environment.")
        url = "https://api.openai.com/v1/embeddings"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        vectors: List[List[float]] = []
        async with httpx.AsyncClient() as client:
            for i in range(0, len(texts), 64):
                batch = texts[i : i + 64]
                response = await client.post(
                    url,
                    json={"model": self.embed_model, "input": batch},
                    headers=headers,
                    timeout=120.0,
                )
                response.raise_for_status()
                items = sorted(response.json()["data"], key=lambda d: d["index"])
                vectors.extend(item["embedding"] for item in items)
        return vectors

    async def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return await self.chat(messages)

    async def chat(self, messages: List[Dict[str, str]]) -> str:
        if not self.api_key:
            raise ValueError("OpenAI API key not set. Please set OPENAI_API_KEY in the environment.")
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0.2
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, headers=headers, timeout=600.0)
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
