import os, requests, json
from .base import LLMProvider

class OpenAICompatProvider(LLMProvider):
    def __init__(self, base_url:str=None, api_key:str=None, timeout:int=120):
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL","https://api.openai.com/v1")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY","")
        self.timeout = timeout

    def generate(self, prompt:str, model:str="gpt-4o-mini", max_tokens:int=512) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type":"application/json"}
        payload = {
            "model": model,
            "messages":[{"role":"user","content":prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.2
        }
        r = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"]
