from abc import ABC, abstractmethod

class LLMProvider(ABC):
    @abstractmethod
    def generate(self, prompt:str, model:str, max_tokens:int=512) -> str:
        ...
