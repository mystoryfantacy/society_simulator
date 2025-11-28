import abc

class BaseLLMClient(abc.ABC):
    @abc.abstractmethod
    def call(self, prompt: str, request_name: str = "any_prompt", model: str = None):
        pass