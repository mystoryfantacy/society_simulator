import uuid
import random
import time
import string
from mongoengine import Document, StringField, DictField, UUIDField, IntField
# from mongoengine.errors import DuplicateKeyError

from utils.id_generator import IDGenerator

# Base62 字符集
BASE62_ALPHABET = string.digits + string.ascii_uppercase + string.ascii_lowercase
BASE62_BASE = len(BASE62_ALPHABET)

# Base62 转换函数
def int_to_base62(num):
    """将整数转换为 Base62 编码字符串"""
    if num == 0:
        return BASE62_ALPHABET[0]
    
    base62_str = []
    while num:
        base62_str.append(BASE62_ALPHABET[num % BASE62_BASE])
        num //= BASE62_BASE
    
    return ''.join(reversed(base62_str))

# 生成 5 位 Base62 的 identity
def generate_identity():
    """生成一个唯一的 Base62 编码的 identity"""
    id_gen = IDGenerator("soul_object")
    unique_number = id_gen.generate_id()

    # 将唯一数字转换为 5 位 Base62 编码
    base62_id = int_to_base62(unique_number)
    
    # 确保是 5 位长度的 identity，若不足 5 位则前补零
    return base62_id.zfill(5)

class Soul(Document):
    id = UUIDField(primary_key=True, default=uuid.uuid4, binary=False)
    name = StringField(required=True)
    full_name = StringField(required=True)
    identity = StringField(required=True, unique=True)  # 设置唯一性
    personality = DictField()
    rebirth_count = IntField()

    @classmethod
    def create_soul(cls, name, full_name):
        """确保生成唯一的 Soul 实例"""
        while True:
            # 生成唯一的 identity
            identity = generate_identity()

            try:
                # 尝试保存
                soul = cls(name=name, full_name=full_name, identity=identity, rebirth_count=0)
                soul.save()
                return soul
            # except DuplicateKeyError:
            except Exception as e:
                # 如果生成的 identity 已经存在，捕获异常并重新生成
                raise(e)
                continue

if __name__ == '__main__':
    # 示例：创建一个 Soul 实例
    soul = Soul.create_soul("John", "John Doe")
    print(f"Generated Soul Identity: {soul.identity}")