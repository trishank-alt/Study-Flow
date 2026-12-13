import os
import httpx
from typing import List, Dict, Optional
from app.ai.providers.provider import BaseLLMProvider


class OllamaProvider(BaseLLMProvider):
    def __init__(
        self,
        model_name: str = "qwen2.5-coder:14b",
        ollama_url: str = "http://127.0.0.1:11434",
        embed_model: Optional[str] = None,
    ):
        self.model_name = model_name
        self.ollama_url = ollama_url
        self.embed_model = embed_model or os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")

    def embedding_model_name(self) -> Optional[str]:
        return self.embed_model

    async def embed(self, texts: List[str]) -> Optional[List[List[float]]]:
        if not texts:
            return []
        base = self.ollama_url.rstrip("/")
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{base}/api/embed",
                json={"model": self.embed_model, "input": texts},
                timeout=120.0,
            )
            if resp.status_code == 404:
                # Fallback for older Ollama versions using /api/embeddings
                vectors: List[List[float]] = []
                for text in texts:
                    single = await client.post(
                        f"{base}/api/embeddings",
                        json={"model": self.embed_model, "prompt": text},
                        timeout=120.0,
                    )
                    single.raise_for_status()
                    vectors.append(single.json()["embedding"])
                return vectors
            resp.raise_for_status()
            return resp.json()["embeddings"]

    async def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return await self.chat(messages)

    async def chat(self, messages: List[Dict[str, str]]) -> str:
        url = f"{self.ollama_url.rstrip('/')}/api/chat"
        payload = {
            "model": self.model_name,
            "messages": messages,
            "stream": False
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, timeout=600.0)
            response.raise_for_status()
            data = response.json()
            return data["message"]["content"]
