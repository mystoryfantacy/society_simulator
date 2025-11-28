from .llm_api import BaseLLMClient

class LLMManager:
    """LLM管理类

    提供统一的LLM管理机制，支持从多个来源加载LLM：
    """ 
    @staticmethod
    def build(mock_llm=False, mock_data_path = None, **kwargs) -> BaseLLMClient:
        if mock_llm:
            llm_mock_data_path = mock_data_path
            if llm_mock_data_path == '' or llm_mock_data_path is None:
                raise ValueError('mock_llm is True, but llm_mock_data_path is empty')
            from .llm_mock import LLMClient as MockLLM
            llm = MockLLM(llm_mock_data_path)
            return llm
        else:
            from .llm_api import LLMClient as AliyunLLM
            llm = AliyunLLM()
            return llm
