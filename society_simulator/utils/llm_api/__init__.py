import munch
# from adv_world_with_ai.infra.aliyun import LLMManager
from .aliyun import LLMManager
from .llm_response_cache import LLMResponseCache
from .base_client import BaseLLMClient

class LLMClient(BaseLLMClient):
    def __init__(self, enable_cache=False):
        super().__init__()
        self.llm_client = None
        self.enable_cache = enable_cache

    def init(self):
        self.llm_client = LLMManager.build()

        self.llm_cache = None

        if self.enable_cache:
            self.llm_cache = LLMResponseCache()

    def call(self, prompt, request_name="any_prompt", model=None):
        if self.llm_client is None:
            self.init()
        if self.llm_cache:
            cached_response = self.llm_cache.get_response(prompt)
            if cached_response:
                return cached_response
        llm_reponse = self.llm_client.call(prompt=prompt, model=model)
        if self.llm_cache:
            self.llm_cache.insert_cache_entry(prompt, llm_reponse, request_name)
        return llm_reponse