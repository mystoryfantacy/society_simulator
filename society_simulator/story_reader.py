from datetime import datetime

from data_models.soul import Soul
from data_models.story import Story

from typing import Union, Optional

from datetime import datetime, timezone

import random

import json

import textwrap

def to_aware_datetime(time_str: Union[str, datetime]) -> Optional[datetime]:
    """
    将 ISO 8601 格式的时间字符串（例如: "2025-01-10T12:00:00Z"）
    转换为带有时区信息（UTC）的 datetime 对象，以便用于 MongoEngine 查询。

    Args:
        time_str: 待转换的时间字符串，或者已是 datetime 对象。

    Returns:
        带有时区信息的 datetime 对象，如果输入无效则返回 None。
    """
    if not time_str:
        return None
    
    # 如果已经是 datetime 对象，直接返回（或者进一步检查是否 aware）
    if isinstance(time_str, datetime):
        # 确保它是一个 aware datetime 对象
        if time_str.tzinfo is None or time_str.tzinfo.utcoffset(time_str) is None:
            # 如果是 naive，假设它是 UTC 并进行替换
            return time_str.replace(tzinfo=timezone.utc)
        return time_str

    try:
        # 1. 处理标准的末尾 'Z' (表示 UTC)
        # Python 3.7+ 的 fromisoformat 不直接支持末尾的 'Z'，需要先移除。
        if time_str.endswith('Z'):
            # 移除 'Z'
            iso_str = time_str[:-1]
        else:
            iso_str = time_str

        # 2. 使用 fromisoformat 转换
        dt_object = datetime.fromisoformat(iso_str)

        # 3. 添加 UTC 时区信息，使其成为 "aware" datetime
        # 这是 MongoEngine 推荐用于 DateTimeField 的做法
        if dt_object.tzinfo is None:
            dt_object = dt_object.replace(tzinfo=timezone.utc)
            
        return dt_object

    except ValueError as e:
        print(f"转换时间字符串失败 '{time_str}': {e}")
        return None

def soul_to_dict(c):
    return {
        # "id": str(c.id),
        "id": c.identity,
        "name": c.name,
        "full_name": c.full_name,
        "personality": c.personality,
        "rebirth_count": c.rebirth_count,
    }

def soul_info_to_dict(soul_info):
    return [{
        "soul_id": s.soul_id,
        "cycle": s.cycle,
        "character": s.character,
        "name": s.name,
        "age": s.age,
    } for s in soul_info ]

def story_to_dict(s):
    return {
        "id": str(s.id),
        "characters": s.characters,
        "title": s.title,
        "brief": s.brief,
        "story": s.story,
        "soul_info": soul_info_to_dict(s.soul_info),
        "time": s.time.isoformat(),
        "tag": s.tag,
    }


def get_all_souls():
    roles = Soul.objects.all()
    data = [soul_to_dict(c) for c in roles]
    # data_str = json.dumps(data, indent=2, ensure_ascii=False)
    # print(data_str)
    return data


def get_all_storys():
    storys = Story.objects.all()
    data = [story_to_dict(s) for s in storys]
    # data_str = json.dumps(data, indent=2, ensure_ascii=False)
    # print(data_str)
    return data


def get_stories_by_soul(
    soul_id: str, 
    cycle: int = None, 
    reverse: bool = False, 
    start_time: Optional[datetime | str] = None  # 新增的参数
):
    """
    根据 soul_id 和 cycle 查询 Story，并可选择从特定时间之后开始查询。
    """

    # 基础查询条件
    query_conditions = {
        "soul_info__match": {
            'soul_id': soul_id,
        }
    }

    if cycle:
        query_conditions['soul_info__match']['cycle'] = cycle

    # --- 添加时间查询条件 ---
    if start_time is not None:
        # time__gt: 查找 time 字段的值大于 (Greater Than) 给定 start_time 的文档
        start_time = to_aware_datetime(start_time)
        query_conditions["time__gt"] = start_time
    
    # 设置排序
    order = "-time" if reverse else "time"
    
    # 执行查询
    story = Story.objects(
        **query_conditions
    ).order_by(order)

    data = [story_to_dict(s) for s in story]

    # data_str = json.dumps(data, indent=2, ensure_ascii=False)

    # print(data_str)

    return data

def format_chinese_text_enhanced(text, width=50):
    """增强版中文文本格式化，避免在标点前换行"""
    lines = []
    current_line = ""
    
    # 不希望出现在行首的字符（标点符号）
    avoid_start_chars = '，。！？；：」》）』】〕〉》〕〗〞〟＂＇｀〉》〕〗〞〟＂＇｀'
    # 不希望出现在行尾的字符（开引号等）
    avoid_end_chars = '「『（【〔〈《〔〖〝〝"\'‘"\'‘'
    
    for char in text:
        # 如果当前行加上这个字符不会超过宽度
        if len(current_line) + len(char) <= width:
            current_line += char
        else:
            # 检查是否需要调整换行位置
            if current_line and current_line[-1] in avoid_end_chars:
                # 如果行尾是不希望的字符，将最后一个字符移到下一行
                last_char = current_line[-1]
                lines.append(current_line[:-1])
                current_line = last_char + char
            elif char in avoid_start_chars and current_line:
                # 如果下一个字符是不希望出现在行首的字符，将当前字符加入当前行
                lines.append(current_line + char)
                current_line = ""
            else:
                # 正常换行
                lines.append(current_line)
                current_line = char
    
    # 添加最后一行
    if current_line:
        lines.append(current_line)

    if lines:
        lines[0] = '   ' + lines[0] 
    
    return '\n '.join(lines)

# if __name__ == '__main__':
#     get_all_souls()

#     get_stories_by_soul('00001')
avatars = [
    # 通用人物
    '🧑',  # 中性人物
    '👨',  # 男性
    '👩',  # 女性

    # 具体角色类型
    '🦸',  # 超级英雄
    '🦹',  # 超级反派  
    '🧙',  # 魔法师
    '🧚',  # 精灵
    '🧛',  # 吸血鬼
    '🧜',  # 美人鱼
    '🧝',  # 精灵
    '👼',  # 天使
    '🤴',  # 王子
    '👸',  # 公主
    '💂'  # 守卫
]

class StoryReader:
    def __init__(self, characters_data, stories_data):
        """
        初始化阅读器
        :param characters_data: 人物数据列表
        :param stories_data: 故事数据列表  
        """
        self.characters = characters_data
        self.stories = stories_data
        self.current_character = None
        
    def display_characters(self):
        """显示所有人物信息"""
        print("\n" + "="*60)
        print("📚 故事人物列表")
        print("="*60)

        self.characters = get_all_souls()
        
        for i, character in enumerate(self.characters, 1):
            print(f"{i}. {character['id']} {character['name']} ({character['full_name']})")
            print(f"   性格: {character['personality']['summary']}")
            print(f"   重生次数: {character['rebirth_count']}")
            print()
    
    def select_character(self):
        """选择人物"""
        while True:
            try:
                choice = input("请选择人物编号 (输入 'q' 退出): ").strip()
                
                if choice.lower() == 'q':
                    return False
                
                choice_num = int(choice)
                if 1 <= choice_num <= len(self.characters):
                    self.current_character = self.characters[choice_num - 1]
                    return True
                else:
                    print(f"请输入 1-{len(self.characters)} 之间的数字")
                    
            except ValueError:
                print("请输入有效的数字")
            except KeyboardInterrupt:
                print("\n\n再见！")
                return False
    
    def get_character_stories(self, soul_id):
        """获取指定人物的所有故事"""
        character_stories = {}
        
        self.stories = get_stories_by_soul(soul_id)

        for story in self.stories:
            # 检查故事中是否包含该人物
            age = None
            for soul in story['soul_info']:
                if soul['soul_id'] == soul_id:
                    age = soul['age']
                    break

            if age is None:
                print(f"[Error] got an invalid age for soul {soul_id}")
                return character_stories
            
            if age not in character_stories:
                character_stories[age] = []
            
            character_stories[age].append({
                'title': story['title'],
                'brief': story['brief'],
                'story': story['story'],
                'age': age,
                'time': story['time'],
                'tags': story.get('tag', [])
            })
    
        # 按年龄排序
        # character_stories.sort(key=lambda x: x['age'] if x['age'] is not None else 0)
        return character_stories
    
    def format_story_display(self, stories):
        """格式化显示故事"""
        print(f"\n🎭 {self.current_character['name']} 的故事")
        print("-" * 60)
        
        if not stories:
            print("暂无该人物的故事内容")
            return
        
        ages = list(stories.keys())
        ages.sort()
        
        avatar = random.choice(avatars)


        for age in ages:
            print(f"{avatar} {self.current_character['name']} (年龄: {age}岁)")
            print("=" * 40)
            for i, story in enumerate(stories[age], 1):
                print(f"\n 📖 第{i}段故事", end="")
                print(":", story['title'])
                print('', "-" * 40)

                if story['brief']:
                    print('     |**', story['brief'])

                # 格式化故事文本，每行适当长度
                story_text = story['story']
                # words_per_line = 50
                # lines = []
                
                # # 简单的文本换行处理
                # words = story_text.split()
                # current_line = []
                # current_length = 0
                
                # for word in story_text:
                #     if current_length + len(word) + 1 <= words_per_line:
                #         current_line.append(word)
                #         current_length += len(word) + 1
                #     else:
                #         lines.append("   ".join(current_line))
                #         current_line = [word]
                #         current_length = len(word)
                
                # if current_line:
                #     lines.append(" ".join(current_line))
                
                # # 打印格式化后的文本
                # for line in lines:
                #     print(f"    {line}")

                # 使用 textwrap 格式化中文文本
                wrapped_text = format_chinese_text_enhanced(story_text)
                
                # 打印格式化后的文本
                print(f"  {wrapped_text}")

                
                # 显示标签（如果有）
                if story['tags']:
                    print(f"\n    标签: {', '.join(story['tags'])}")
            print('-' * 40)
            print('\n')
    
    def run(self):
        """运行阅读器主循环"""
        print("欢迎使用故事阅读器！")
        
        while True:
            # 显示人物列表
            self.display_characters()
            
            # 选择人物
            if not self.select_character():
                break
            
            # 获取并显示该人物的故事
            character_stories = self.get_character_stories(self.current_character['id'])
            self.format_story_display(character_stories)
            
            # 询问是否继续
            continue_choice = input("\n是否继续阅读其他人物的故事？(y/N): ").strip().lower()
            if continue_choice not in ['y', 'yes', '是']:
                print("感谢使用，再见！")
                break

# 示例数据
def get_sample_data():
    """获取示例数据"""
    characters_data = [
        {
            'id': '00001',
            'name': '孙敏',
            'full_name': '孙敏',
            'personality': {'summary': '机智勇敢'},
            'rebirth_count': 74
        },
        {
            'id': '00002',
            'name': '李雷',
            'full_name': '李雷',
            'personality': {'summary': '胆小怯懦'},
            'rebirth_count': 84
        },
        {
            'id': '00003',
            'name': '王萍',
            'full_name': '王萍',
            'personality': {'summary': '寡淡冷漠'},
            'rebirth_count': 67
        },
        {
            'id': '00004',
            'name': '韩梅梅',
            'full_name': '韩梅梅',
            'personality': {'summary': '热情友好'},
            'rebirth_count': 82
        }
    ]
    
    stories_data = [
        {
            'id': 'f0afc549-d0be-429d-9c1b-eac1763fe55f',
            'characters': ['00001'],
            'story': '在一座古老府邸中，孙敏(74世, ID00001)于庄重仪式中降生，府邸内外张灯结彩，各方势力纷纷送来贺礼。其出生即被赋予象征意义，家族长老在仪式上宣布其为未来继承者，预示其将承担家族核心责任。外界对此高度关注，许多势力开始调整对家族的态度与策略。',
            'soul_info': [
                {
                    'soul_id': '00001',
                    'cycle': 74,
                    'character': '1',
                    'name': '孙敏(74世, ID00001)',
                    'age': 1
                }
            ],
            'time': '2025-11-27T10:22:33.126000',
            'tag': []
        },
        {
            'id': '633386be-1861-4ce0-a77f-508f02986eb9',
            'characters': ['00001'],
            'story': '夜深，孙敏(74世, ID00001)在雕花木床上轻轻啜泣，母亲披衣走近，将她抱入怀中，轻拍后背，哼着古老儿歌。灯光映着母亲侧脸，温和清晰。孙敏在怀抱中安静下来，小手抓着母亲衣襟，重新沉入安稳梦境。',
            'soul_info': [
                {
                    'soul_id': '00001',
                    'cycle': 74,
                    'character': '1',
                    'name': '孙敏(74世, ID00001)',
                    'age': 2
                }
            ],
            'time': '2025-11-27T10:22:48.058000',
            'tag': []
        },
        {
            'id': '3efd4fd2-97c4-40fc-b2fb-bd958b5f2427',
            'characters': ['00001'],
            'story': '清晨阳光洒进庭院，孙敏(74世, ID00001)站在父亲面前，努力模仿着父亲的口型，一字一字地学说话。父亲微笑着纠正几次后，手机响起，神情一紧，匆匆说了句"好好练"便转身离去。孙敏张着嘴，词卡在喉咙里，望着父亲的背影，小手缓缓垂下。她眨了眨眼，轻轻抿嘴，踮起脚尖朝父亲的方向探身，却终究没喊出声。',
            'soul_info': [
                {
                    'soul_id': '00001',
                    'cycle': 74,
                    'character': '1',
                    'name': '孙敏(74世, ID00001)',
                    'age': 3
                }
            ],
            'time': '2025-11-27T10:23:03.905000',
            'tag': []
        }
    ]
    
    return characters_data, stories_data

def main():
    """主函数"""
    # 获取数据（这里使用示例数据，你可以替换为从数据库获取）
    characters_data, stories_data = get_sample_data()
    
    # 创建阅读器实例
    reader = StoryReader(characters_data, stories_data)
    
    # 运行阅读器
    try:
        reader.run()
    except KeyboardInterrupt:
        print("\n\n程序已退出")
    except Exception as e:
        print(f"程序出现错误: {e}")

if __name__ == "__main__":
    main()