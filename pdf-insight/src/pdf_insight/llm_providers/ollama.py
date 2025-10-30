import requests, json, os, time
from .base import LLMProvider

class OllamaProvider(LLMProvider):
    def __init__(self, base_url:str=None, timeout:int=120):
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL","http://localhost:11434")
        self.timeout = timeout

    def generate(self, prompt:str, model:str="mistral:7b-instruct", max_tokens:int=512) -> str:
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": model,
            "prompt": prompt,
            "options": {"num_predict": max_tokens}
        }
        r = requests.post(url, json=payload, stream=True, timeout=self.timeout)
        r.raise_for_status()
        # Ollama streamer JSON per linje; samle 'response'
        out = []
        for line in r.iter_lines():
            if not line:
                continue
            data = json.loads(line.decode("utf-8"))
            if "response" in data:
                out.append(data["response"])
        return "".join(out).strip()
