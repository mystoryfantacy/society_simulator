from mongoengine import *

# 2. 定义序列模型 (Schema)
class Sequence(Document):
    name = StringField(required=True, unique=True)
    value = IntField(required=True, default=0)
    meta = {
        'collection': 'sequences',
        'indexes': ['name']
    }
    def __str__(self):
        return f"Sequence: '{self.name}' (Current Value: {self.value})"

# 3. 最终修正的 IDGenerator 类
class IDGenerator:
    """
    基于 MongoDB 的 64 位整数 ID 生成器 (已修正并优化)。
    """
    def __init__(self, sequence_name="default_sequence"):
        self.sequence_name = sequence_name
        print(f"ID Generator for '{self.sequence_name}' is ready.")

    def generate_id(self) -> int:
        """
        生成一个唯一的、递增的 64 位整数 ID。
        使用原子操作 modify 配合 upsert=True。
        """
        try:
            # $inc 操作符会自动处理字段不存在的情况。
            updated_sequence = Sequence.objects(name=self.sequence_name).modify(
                upsert=True,
                new=True,
                inc__value=1
            )
            return updated_sequence.value

        except Exception as e:
            print(f"生成 ID 时发生错误: {e}")
            raise

    def reset(self) -> None:
        """
        重置指定序列的计数器为 0。
        如果序列不存在，则会创建它并设置值为 0。
        """
        try:
            Sequence.objects(name=self.sequence_name).modify(
                upsert=True,  # Create the sequence if it doesn't exist
                set__value=0  # Set the value to 0
            )
            # logger.info(f"Sequence '{self.sequence_name}' has been reset to 0.")
        except OperationError as oe:
            # logger.error(f"A database operation error occurred while resetting sequence '{self.sequence_name}': {oe}")
            raise
        except Exception as e:
            # logger.error(f"An unexpected error occurred while resetting sequence '{self.sequence_name}': {e}")
            raise