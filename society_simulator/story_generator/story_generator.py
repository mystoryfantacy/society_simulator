# story_generator.py
from typing import Dict
from data_models.models import Character
from utils.llm_api import LLMClient

from data_models.story import get_character_story, Story, SoulInfo
import json

llm_client = LLMClient()

prompt_01="""
你是一名人生故事叙述者，需要根据角色的命运主线来解释一个外部事件。

【角色命运设定】
- 动机（motivation）：{motivation}
- 情绪（emotion）：{emotion}
- 行为倾向（action）：{action}
- 命运投射规则（destiny_projection）：{destiny_projection}

【外部事件】
- {event}

【生成要求】
1. 将外部事件按照“命运投射规则”进行解释，让事件看起来像是命运对角色的推动或提醒。
2. 故事必须体现角色当前的动机、情绪和行为倾向，而不仅仅是描述事件本身。
3. 事件不是客观发生，而是通过角色的命运视角被主观加工。
4. 故事风格要内敛、带心理描写、暗含宿命感。
5. 字数在 150–250 字之间。
6. 不出现“motivation”、“emotion”这些术语，改用自然叙事表达。
7. 不要解释命运规则，而是自然地体现出它的影响。

请根据以上内容，生成一段当年发生的小故事。

"""


writter_prompt=r"""
你是一个都市小说故事作家，现在请按照以下设定和要求写一段都市小说故事片段。

当前故事的参与角色介绍(包括角色基本信息和履历)：

[[:characters]]

当前的主要写作任务：

[[:task]]

写作要求：

[[:requirement]]

[[:life_state]]

故事中只能出现有过介绍的角色，不要出现任何其他角色。
角色名字的格式为："姓名(轮回次数，ID)"。
每个角色都是主角，请以中立第三人称视角来写。
编写故事前请仔细阅读角色的人生履历，保证新故事符合人物履历。字数要符合写作要求的限制。
新写的故事要基于人物过往履历有新的发展，而不是重复或者单纯回顾。

严格按照以下json格式给出故事内容：

{
"title" : 故事的标题
"brief" : 客观地简要地介绍发生的是什么事件
"story" : 完整的故事内容
}

"""

writter_prompt_2=r"""

你是一个都市小说故事作家，现在请你按照以下要求写一篇符合都市风格的故事片段。

我会提供下面几个信息：

1. 人物信息： 

故事中要出现的角色的当前人生状态和关键过往历史：

当前人生状态是指角色当前的主要心理动机、情绪状态和行为方式，故事中人物言行要符合当前的状态。

过往历史是人物当前已经发生的关键事件和转折，新写的故事内容要与过往经历一致，不能出现和过往矛盾的情节和言行。

注意你写的故事中的人物只能有以下几个：

[[:characters]]


2. 客观情景及结果：
现实中客观发生的、可被记录到的事件。
事件结果 = 事件直接导致的客观变化。
这些内容不包含任何心理推断与命运含义。

本次故事的客观情景及结果如下：

[[:story]]


3. 角色命运性的外在结果以及内在的主观解释：

命运性外在结果是指事件对角色“人生轨迹、地位、关系、机会”造成的外在性改变。属于命运层面的影响（但仍然是客观、外在、社会性的），不能出现心理描述，也不能出现角色对这些变化的理解。
主观解释是角色如何理解事件、如何解释命运性的变化、由此形成的心理、性格与信念倾向。

本次故事涉及主要角色的命运结果和主观解释如下：

[[:fate_and_belief]]


写作要求：

[[:requirement]]

严格按照以下json格式给出故事内容：

{
"title" : 故事的标题
"brief" : 客观地简要地介绍发生的是什么事件
"story" : 完整的故事内容
}

故事中只能出现人物信息部分提到的角色，不要出现任何其他角色。
角色名字的格式为："姓名(轮回次数，ID)"。
编写故事前请仔细阅读角色的人生履历，保证新故事符合人物履历。字数要符合写作要求的限制。

**特别强调：**
情节必须严格符合角色的命运结果，客观事件的内容可以被加工成强化突出角色命运的情节。

请发挥你的想象力，尽可能创作出接近人类水平的故事，不要在故事中重复同一个意象或物品，要尽可能自然。

"""


extract_info_prompt=r"""

我要按照要求创作一段故事，故事要符合人物的过往经历，所以要从人物履历中抽取出精简有用的信息。

要写作的故事情节为：

[[:spot]]

涉及的人物有：

[[:characters]]

要抽取的目标人物：

[[:target]]

目标人物的过往经历信息：

[[:history]]

[[:life_state]]

请根据写作目标整合浓缩目标人物的过往经历信息，之后会基于这些信息创作新的故事。
直接给出整合后的目标人物的过往经历，不要加任何其他内容。只要目标人物的经历信息，要保留必要的对话和人际互动。
你的任务是要理解整合抽取精简的与要写的情节最相关的信息和记忆，而不是复制，整合后的信息要在400字以内。

"""

make_news_prompt=r"""

请把下面的故事变成一个150字左右的新闻稿，以“据报道”开头：

给定的故事:

[[:story]]

直接给出编写的新闻稿内容，不要加任何其他引导或内容。

"""

def try_extract_json(text):
    dict_start = text.find('{')
    dict_end = text.rfind('}')

    list_start = text.find('[')
    list_end = text.rfind(']')
    if dict_start == -1 or dict_end == -1:
        dict_len = -1
    else:
        dict_len = dict_end - dict_start + 1
    if list_start == -1 or list_end == -1:
        list_len = -1
    else:
        list_len = list_end - list_start + 1

    if dict_len >= list_len and dict_len > 0:
        return text[dict_start:dict_end+1]
    elif list_len > dict_len:
        return text[list_start:list_end+1]
    print("No JSON object found in the text.")
    return "{}"

class StoryGenerator:
    def generate_story(self, prompt: str, requirement: str, assigned_roles: Dict[str, Character], topic: Dict[str, Dict] = {}) -> str:
        """
        This is a placeholder for a real AI model call.
        It generates a simple story based on the roles.
        """
        # names = [char.name for char in assigned_roles.values()]
        # story = (
        #     f"这是一个关于 {', '.join(names)} 的故事。\n"
        #     "夜深了，台灯下，小小的身影还在为即将到来的升学考试奋笔疾书。..."
        #     "（这里是AI根据上面的Prompt生成的一段精彩的小说故事）...\n"
        #     f"无论结果如何，这次考试在每个人的心中都留下了深刻的烙印。"
        # )

        # life_state = ""
        # life_state_map = {}
        # for name,info in topic.items():
        #     s = f"{name}贯穿一生的课题为{info['theme']}\n现在的情绪状态为{info['emotion']}\n当前心理状态下的行为模式为{info['action']}"
        #     life_state_map[name] = s
        #     life_state = life_state + s + '\n'
        # if life_state:
        #     life_state = "故事中必须体现出以下人物的心理和行为状态：\n" + life_state
        # else:
        #     for c in assigned_roles.values():
        #         if c.runtime.participate_story_number() == 1:
        #             raise ValueError("life_state is empty!")

        fate_and_belief = {}    
        for name, info in topic.items():
            fate_and_belief[name] = {
                '命运作用' : info['objective_result'],
                '主观投射': info['subjective_interpretation']
            }


        chars = json.dumps([c.name for c in assigned_roles.values()], indent=2, ensure_ascii=False)

        character_infos = []
        for c in assigned_roles.values():
            info = {
                'name' : c.name,
                'age' : c.age
            }
            story = get_character_story(c.id)

            if len(story) > 2:
                p = extract_info_prompt
                p = p.replace('[[:spot]]', prompt)
                p = p.replace('[[:target]]', c.name)
                p = p.replace('[[:characters]]', chars)
                p = p.replace('[[:history]]', json.dumps(story, indent=2, ensure_ascii=False))

                if c.name in topic:
                    p = p.replace('[[:life_state]]', '人物当前心理状态为：\n' + topic[c.name]['motivation'] + ';' + topic[c.name]['emotion'])
                else:
                    p = p.replace('[[:life_state]]', '')

                history = llm_client.call(p)

                info['人生履历'] = history
            else:
                info['人生履历'] = story

            if c.name in topic:
                info['心理动机'] = topic[c.name]['motivation']
                info['情绪状态'] = topic[c.name]['emotion']
                info['行为模式'] = topic[c.name]['action']
            character_infos.append(info)

        # p = writter_prompt
        # p = p.replace('[[:characters]]', json.dumps(character_infos, indent=2, ensure_ascii=False))
        # p = p.replace('[[:task]]', prompt)
        # p = p.replace('[[:requirement]]', requirement)
        # p = p.replace('[[:life_state]]', life_state)

        p = writter_prompt_2
        p = p.replace('[[:story]]', prompt)
        p = p.replace('[[:fate_and_belief]]', json.dumps(fate_and_belief, indent=2, ensure_ascii=False))
        p = p.replace('[[:characters]]', json.dumps(character_infos, indent=2, ensure_ascii=False))
        p = p.replace('[[:requirement]]', requirement)

        print("**** prompt=", p)
        story = llm_client.call(p)
        # story = f"story: {prompt}"
        story = json.loads(try_extract_json(story))

        Story(
            characters=[assigned_roles['A'].id] + [c.id for r,c in assigned_roles.items() if r != 'A'],
            story=story['story'],
            title=story['title'],
            brief=story['brief'],
            tag=[],
            soul_info=[
                SoulInfo(
                    soul_id=c.soul.identity, 
                    cycle=c.soul.rebirth_count, 
                    character=c.id, 
                    name=c.name, 
                    age=c.age
                ) for c in assigned_roles.values()
            ]
        ).save()
        return story

    def publish_story(self, story, characters):
        p = make_news_prompt
        p.replace('[[:story]]', story)

        news = llm_client.call(p)

        Story(
            characters= [c.id for c in characters],
            story=news,
            title='世界新闻',
            brief='一则世界新闻',
            tag=[],
            soul_info=[
                SoulInfo(
                    soul_id=c.soul.identity, 
                    cycle=c.soul.rebirth_count, 
                    character=c.id, 
                    name=c.name, 
                    age=c.age
                ) for c in characters
            ]
        ).save()
        return story
    
    @classmethod
    def save_story(cls, story, characters, title="", brief=""):
        Story(
            characters=[c.id for c in characters],
            story=story,
            title=title,
            brief=brief, 
            tag=[],
            soul_info=[
                SoulInfo(
                    soul_id=c.soul.identity, 
                    cycle=c.soul.rebirth_count, 
                    character=c.id, 
                    name=c.name, 
                    age=c.age
                ) for c in characters
            ]
        ).save()
