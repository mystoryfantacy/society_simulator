import os
from openai import OpenAI
from ..base_client import BaseLLMClient

class LLMClient:
    def __init__(self):

        api_key = os.getenv("ALIYUN_API_KEY")

        if not api_key:
            raise RuntimeError("Please set aliyun api key by env var 'ALIYUN_API_KEY'. Get api key from https://help.aliyun.com/zh/model-studio/developer-reference/get-api-key")

        self.client = OpenAI(
            # 若没有配置环境变量，请用百炼API Key将下行替换为：api_key="sk-xxx",
            api_key=os.getenv("ALIYUN_API_KEY"), # 如何获取API Key：https://help.aliyun.com/zh/model-studio/developer-reference/get-api-key
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )

    def call(self, prompt: str, model : str = None):
        if model is None:
            model = 'qwen-plus-2025-04-28'
            # model = 'deepseek-v3.1'
            # model = 'deepseek-v3'

        completion = self.client.chat.completions.create(
            model=model,
            messages=[
                {'role': 'system', 'content': ""},
                {'role': 'user', 'content': prompt}
            ]
        )
        return completion.choices[0].message.content
