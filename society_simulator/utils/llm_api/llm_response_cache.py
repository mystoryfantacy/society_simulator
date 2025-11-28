import uuid
import logging
from typing import Optional, Dict, Any, List

from datetime import datetime, timezone

from mongoengine import Document, fields

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LLMResponseCacheEntry(Document):
    cache_id = fields.StringField(required=True, unique=True)
    input_prompt = fields.StringField(required=True)
    name = fields.StringField(required=True)
    tags = fields.ListField(fields.StringField())
    response = fields.StringField(required=True)
    created_at = fields.DateTimeField(default=datetime.now(timezone.utc))

    meta = {
        'collection': 'llm_response_cache',
        'indexes': [
            {'fields': ['input_prompt'], 'unique': True}
        ]
    }

class LLMResponseCache:
    def __init__(
        self
    ):
        """初始化 LLM 响应缓存 (仅使用 MongoDB)

        Args:
            mongodb_manager: MongoDB 管理器实例
            mongo_collection_name: MongoDB 集合名称
        """
        pass

    def get_response(
        self,
        input_prompt: str,
        name: Optional[str] = None, # 保留 name 和 tags 以便未来可能的扩展或记录
        tags: Optional[List[str]] = None,
    ) -> Optional[str]:
        """通过精确匹配 input_prompt 从 MongoDB 获取缓存的响应

        Args:
            input_prompt: LLM 的输入提示
            name: (未使用，保留) 缓存条目的可选名称
            tags: (未使用，保留) 缓存条目的可选标签列表

        Returns:
            LLM 的响应文本，如果未命中缓存则返回 None。
        """
        try:
            logger.info(f"Querying MongoDB for exact match on input_prompt.")

            cached_data = LLMResponseCacheEntry.objects(input_prompt=input_prompt).first()

            if cached_data and "response" in cached_data:
                logger.info("Exact match found in MongoDB. Returning cached response.")
                return cached_data.get("response")
            else:
                if cached_data and "response" not in cached_data:
                    logger.warning("Exact match found in MongoDB but response is missing.")
                logger.info("No exact match found for input_prompt in MongoDB. Cache miss.")
                return None

        except Exception as e:
            logger.error(f"Error in get_response: {e}", exc_info=True)
            return None

    def insert_cache_entry(
        self,
        input_prompt: str,
        llm_response: str,
        name: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> str:
        """插入新的缓存条目到 MongoDB

        Args:
            input_prompt: 输入提示
            llm_response: LLM 的响应
            name: 可选的名称
            tags: 可选的标签列表

        Returns:
            生成的缓存 ID
        """
        try:
            # 生成新的缓存 ID (仍然有用作唯一标识符)
            new_cache_id = str(uuid.uuid4())

            LLMResponseCacheEntry(
                cache_id=new_cache_id,
                input_prompt=input_prompt,
                name=name,
                tags=tags if tags else [],
                response=llm_response,
            ).save()

            logger.info(f"New cache entry inserted with ID: {new_cache_id}")
            return new_cache_id
        except Exception as e:
            logger.error(f"Error in insert_cache_entry: {e}", exc_info=True)
            raise e

    def query_by_name(self, name: str) -> List[Dict[str, Any]]:
        """根据名称查询 MongoDB 中的缓存条目"""
        logger.info(f"Querying MongoDB for cache entries with name: {name}")
        try:
            results = list(LLMResponseCacheEntry.objects(name=name).all())
            for item in results:
                item.pop('_id', None)
            logger.info(f"Found {len(results)} entries for name '{name}'.")
            return results
        except Exception as e:
            logger.error(f"Error querying MongoDB by name: {e}", exc_info=True)
            return []

    def query_by_tags(self, tags: List[str], match_all: bool = False) -> List[Dict[str, Any]]:
        """根据标签查询 MongoDB 中的缓存条目

        Args:
            tags: 要查询的标签列表
            match_all: 是否需要匹配所有标签 (True) 或任一标签 (False)

        Returns:
            匹配的缓存条目列表
        """
        query_operator = "$all" if match_all else "$in"
        logger.info(f"Querying MongoDB for cache entries with tags ({query_operator}): {tags}")
        try:
            results = list(LLMResponseCacheEntry.objects(tags__all=tags).all())
            for item in results:
                item.pop('_id', None)
            logger.info(f"Found {len(results)} entries matching tags '{tags}' with operator '{query_operator}'.")
            return results
        except Exception as e:
            logger.error(f"Error querying MongoDB by tags: {e}", exc_info=True)
            return []

    def delete_cache_entry(self, cache_id: str) -> bool:
        """根据 cache_id 删除 MongoDB 中的缓存条目"""
        logger.info(f"Attempting to delete cache entry with ID: {cache_id} from MongoDB")
        deleted_mongo = False
        # 移除 deleted_chroma 变量
        # deleted_chroma = False
        try:
            # 从 MongoDB 删除
            LLMResponseCacheEntry.objects(cache_id=cache_id).delete()
            return True
        except Exception as e:
            logger.error(f"Error deleting cache entry {cache_id} from MongoDB: {e}", exc_info=True)
            return False

    def clear_cache(self) -> bool:
        """清空 MongoDB 中的所有缓存条目"""
        logger.warning("Attempting to clear all cache entries from MongoDB collection.")
        try:
            # 清空 MongoDB 集合
            LLMResponseCacheEntry.objects().delete()
            logger.info(f"Deleted all entries from MongoDB collection.")

            return True
        except Exception as e:
            logger.error(f"Error clearing cache: {e}", exc_info=True)
            return False

    def close(self) -> None:
        """关闭资源 (MongoDB 连接由 MongoDBManager 管理)"""
        logger.info("LLMResponseCache resources released (delegated to managers).")