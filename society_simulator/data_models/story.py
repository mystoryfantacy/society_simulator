
import uuid
from mongoengine import EmbeddedDocument, EmbeddedDocumentField, IntField
from mongoengine import Document, StringField, ListField, DateTimeField, UUIDField, DictField
from datetime import datetime, timezone


# 嵌入式文档：定义单个灵魂的信息结构
class SoulInfo(EmbeddedDocument):
    soul_id = StringField(required=True)
    cycle = IntField(required=True)
    character = StringField()
    name = StringField()
    age = IntField()


class Story(Document):
    id = UUIDField(primary_key=True, default=uuid.uuid4, binary=False)
    characters = ListField(StringField())
    story = StringField(required=True)
    title = StringField(required=False)
    brief = StringField(required=False)
    # 更改为 SoulInfo 嵌入式文档的列表
    soul_info = ListField(EmbeddedDocumentField(SoulInfo))
    time = DateTimeField(default=lambda: datetime.now(timezone.utc))
    tag = ListField(StringField())





def get_character_story(character_id):
    storys = list(Story.objects(characters=character_id))
    text = []
    for s in storys:
        info = None
        for i in s.soul_info:
            if i.character == character_id:
                info = i
                break
        # basic_info = f"{info['name']}在{info['age']}岁时发生的故事：\n"
        basic_info = f"{info.age}岁时：\n"
        text.append(basic_info + s.story)

    return text
