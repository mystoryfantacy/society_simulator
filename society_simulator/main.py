import logging

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - [%(levelname)s] - %(message)s",
                    datefmt="%H:%M:%S")

import yaml
from typing import List, Dict

from utils.connect_mongo import connect_mongodb

connect_mongodb()

from data_models.models import Storylet, Character, CharacterState, CharacterHistory
from event_system.event_system import EventSystem, Constraint
from storylet_lib import StoryletLibrary
from data_models.story import Story, get_character_story
from data_models.soul import Soul
from utils.id_generator import IDGenerator

from state_machine import builtin_schema
from state_machine import state_runtime

# from state_machine import organization as org
from story_generator.story_event import Action, StoryEvent

from society.base import build_society, CharacterRuntime, WorldClock

from storylet_lib.core.core_story_controller import CoreStoryController

import random

logger = logging.getLogger('Main')

def load_data_from_yaml_string(yaml_string: str) -> List[Dict]:
    """Loads a list of objects from a YAML string."""
    try:
        data = yaml.safe_load(yaml_string)
        return data if isinstance(data, list) else []
    except yaml.YAMLError as e:
        print(f"Error parsing YAML: {e}")
        return []
    
def load_yaml_file(file_path: str):
    with open(file_path, 'r', encoding='utf-8') as f:
        # 加载YAML数据
        yaml_data = yaml.safe_load(f)
        # 将数据存入字典
        return yaml_data

CHARACTERS_YAML = """
- id: c1
  name: "孙敏"
  gender: "女"
  age: 0
  interests: ["钢琴", "文学", "音乐"]
  tags: []
  relations: []
  history: []
  state: {}
  profession: 学生
- id: c2
  name: "李雷"
  gender: "男"
  age: 0
  interests: ["足球", "游戏"]
  tags: []
  relations: []
  history: []
  state: {}
  profession: 学生
- id: c3
  name: "王萍"
  gender: "女"
  age: 0
  interests: ["教育", "阅读"]
  tags: []
  relations: []
  history: []
  state: {}
  profession: 学生
- id: c4
  name: "韩梅梅"
  gender: "女"
  age: 0
  interests: ["绘画"]
  tags: []
  relations: []
  history: []
  state: {}
  profession: 学生
"""

class RuntimeConstraint(Constraint):
    
    @classmethod
    def type_list(cls):
        return ['state_equal']
    
    @classmethod
    def check(cls, system, event, role_assign, constriant):
        if constriant.type == 'state_equal':
            assert isinstance(constriant.value, dict)
            assert 'A' in constriant.value['roles']
            logger.warning(f"A state {role_assign['A'].state}")
            for state_k in constriant.value['states']:
              if state_k not in role_assign['A'].state:
                  return False
              ref_s = role_assign['A'].state[state_k]
              for r in constriant.value['roles']:
                  if r not in role_assign:
                      continue
                  c = role_assign[r]
                  if state_k not in c.state or c.state[state_k] != ref_s:
                      return False
            return True
        return False

class OccurrenceConstraint(Constraint):
    
    @classmethod
    def type_list(cls):
        return ['occurrence']
    
    @classmethod
    def check(cls, system, event, role_assign, constraint):
        if constraint.type == 'occurrence':
            assert isinstance(constraint.value, int)

        event_k = []
        for r in event.roles:
            event_k.append(str(event.id) + ':' + r.name)

        for k,v in role_assign.items():
            s = 0
            for e in event_k:
                if e in v.runtime.event_record:
                    s += v.runtime.event_record[e]
            if s >= constraint.value:
                return False
        return True
    
class HistoryConstraint(Constraint):
    
    @classmethod
    def type_list(cls):
        return ['history']
    
    @classmethod
    def check(cls, system, event, role_assign, constriant):
        return True

dummy_event = "日子按部就班、平淡无奇，没有什么值得关注的事件。"

def load_events(event_file):
    events_data = load_yaml_file(event_file)
    category = events_data['category']
    raw_events = events_data['events']
    for i,e in enumerate(raw_events):
        e['id'] = category + '-' + str(i)
    return raw_events

SOUlS_YAML = """
- id: c1
  name: "林安若"
  personality:
    summary: 温柔安静、带点文青气息
- id: c2
  name: "苏芷珊"
  personality:
    summary: 学生会或班花风格，聪明外向
- id: c3
  name: "顾晴阑"
  personality:
    summary: 气质清冷，成绩好但性格独特
- id: c4
  name: "江语澜"
  personality:
    summary: 文学社、喜欢写作的类型
- id: c5
  name: "沈亦城"
  personality:
    summary: 城市气质浓、成熟稳重系
- id: c6
  name: "陆星野"
  personality:
    summary: 明朗、阳光运动系
- id: c7
  name: "程未寒"
  personality:
    summary: 带点神秘气质的冷系学霸
- id: c8
  name: "柏景昼"
  personality:
    summary: 文艺风格，有点温和疏离
"""

def create_soul():

    Soul.drop_collection()

    raw_souls = load_data_from_yaml_string(SOUlS_YAML)

    for s in raw_souls:
        name = s['name']
        personality = s['personality']

        soul = Soul.create_soul(name, name)
        soul.personality = personality
        print(f"Generated Soul Identity: {soul.identity} for {soul.name}")
        soul.save()

char_id_gen = IDGenerator('character')
char_id_gen.reset()

def create_character(soul):

    soul.rebirth_count += 1
    char = Character(
        id = str(char_id_gen.generate_id()),
        soul = soul,
        name = f"{soul.name}({soul.rebirth_count}世, ID{soul.identity})",
        age = 0,
        gender = random.choice(['男', '女']),
        interests = []
    )
    soul.save()

    return char

def init_character():
    return [ create_character(s) for s in Soul.objects.all() ]

CharactersMap = {}
OrganizationsMap = {}

class RelationConstraint(Constraint):
    
    @classmethod
    def type_list(cls):
        return ['relation']
    
    @classmethod
    def check(cls, system, storylet, role_assign, constraint):
        if constraint.type == 'relation':
            assert isinstance(constraint.value, dict)

            role_names = constraint.value['roles']
            # Ensure the roles in the constraint are actually filled
            if not all(r in role_assign for r in role_names):
                return True

            char1 = role_assign[role_names[0]]
            char2 = role_assign[role_names[1]]
            
            # Check 'is_not' constraint
            if 'not' in constraint.value:
                if not system.society.check_relation(char1, char2, constraint.value['not'], 'NOT'):
                    return False

            # Check 'is' constraint
            if 'is' in constraint.value:
                if not system.society.check_relation(char1, char2, constraint.value['is'], 'ANY'):
                    return False
            return True

        return False

class WrittingTask:
    
    storylet_lib = None

    def __init__(self, storylet, assigned_roles, is_public=False):
        self.storylet = storylet
        self.assigned_roles = assigned_roles
        self.topic = {}
        self.is_public = is_public

    def __repr__(self):
        return f"story: {self.storylet.title} for {[c.name for c in self.assigned_roles.values()]}"
    
    def short_story(self):
        return storylet_lib.make_short_story(self.storylet, self.assigned_roles, self.is_public)
    
    def ai_writting(self):
        return storylet_lib.execute_event(self.storylet, self.assigned_roles, self.topic, self.is_public)
        


if __name__ == "__main__":

    events = []

    if False:
        create_soul()
        exit()

    Story.drop_collection()

    # --- Data Loading ---
    # In a real app, you would load these from .yml files
    raw_events = load_events('./storylet/storylet_1.yaml')
    events.extend([Storylet(**e) for e in raw_events])
    raw_events = load_events('./storylet/storylet_2.yaml')
    events.extend([Storylet(**e) for e in raw_events])
    # raw_events = load_events('./professions_event.yml')
    # events.extend([Storylet(**e) for e in raw_events])

    all_characters = init_character()

    constraints = [ RuntimeConstraint, OccurrenceConstraint, HistoryConstraint, RelationConstraint ]

    world_clock = WorldClock(end_year=15)
    society = build_society(world_clock)
    society.add_characters(all_characters)

    # --- System Initialization ---
    system = EventSystem(society, constraints)

    storylet_lib = StoryletLibrary(events, system)
    WrittingTask.storylet_lib = storylet_lib

    core_story = CoreStoryController(world_clock, system)

    history_events = []

    society_stories = open('./society_stories.txt', 'w')

    while world_clock.tick_1y():
        logger.info(f' ======= Year: {world_clock.this_year()} ============')
        writting_task = []

        society.characters_update_1y()

        society.organization_update_1y()
 
        society.make_organization_event() 

        society.archive_state()

        for story_event in society.story_events:
            storylet, assigned_roles = storylet_lib.find_storylet_by_event(story_event)
            if storylet:
                system.signoff_storylet(storylet, assigned_roles)
                logger.info(f"make writting task for story: {storylet.title} with actors { [v.name for v in assigned_roles.values()]}")
                writting_task.append(WrittingTask(storylet, assigned_roles))
                story_event.writting_task = writting_task[-1]
                for k,c in assigned_roles.items():
                    c.runtime.append_participate_story(story_event)

        story_events = core_story.get_active_storyevents()
        for storylet, assigned_roles in story_events:
            logger.info(f"get core story {storylet.title} for { [v.name for v in assigned_roles.values()]}")
            story_event = StoryEvent(
                positioned_actors=list(assigned_roles.values()),
                msg=storylet.title
            )
            writting_task.append(WrittingTask(storylet, assigned_roles, is_public=True))
            story_event.writting_task = writting_task[-1]
            society.append_story_event(story_event)
            for k,c in assigned_roles.items():
                c.runtime.append_participate_story(story_event)

        # story_events = storylet_lib.make_random_event()
        for storylet, assigned_roles in storylet_lib.make_random_event():
            system.signoff_storylet(storylet, assigned_roles)
            story_event = StoryEvent(
                positioned_actors=list(assigned_roles.values()),
                msg=storylet.title
            )
            writting_task.append(WrittingTask(storylet, assigned_roles))
            story_event.writting_task = writting_task[-1]
            society.append_story_event(story_event)
            for k,c in assigned_roles.items():
                c.runtime.append_participate_story(story_event)

        society.assign_characters_life_topic()

        society_stories.write(f"===========> Year: {world_clock.this_year()}\n")
        for story in society.story_events:
            # text = story.description()
            # logger.info(text + '\n')
            # society_stories.write(text + '\n')
            # ai_story = story.ai_writting()
            # if ai_story:
            #     society_stories.write('-------------------------\n' + ai_story + '\n')
            story = story.make_and_save_story()
            society_stories.write('-------------------------\n' + str(story) + '\n')
            society_stories.write('\n')

        society_stories.write('\n')

        # history_events.extend(society.story_events)

        souls = society.end_turn()

        new_characters = [create_character(s) for s in souls]

        society.add_characters(new_characters)

        # event.make_general_event()

    #     # writting_tasks = society.make_writting_task()

    #     # generate_story(writting_tasks)

    #     # for t in writting_task:
    #     #     logger.info(f"{t}")
    #     #     # system.execute_event(t.storylet, t.assigned_roles)

    #     end_characters = [c for c in characters if c.runtime.is_end]
    #     characters = [c for c in characters if not c.runtime.is_end]
    #     for c in end_characters:
    #         logger.info(f"{c.name} will be reborn ...")
    #         input()
    #         c = create_character(c.soul)
    #         c.runtime = CharacterRuntime(c)
    #         characters.append(c)
    #     if year % 10 == 0 and char_idx < len(all_characters):
    #         characters.append(all_characters[char_idx])
    #         char_idx += 1
    #     system.update_characters(characters)

    society_stories.close()

    import json
    with open('./character_story.txt', 'w') as f:
        for c in all_characters:
            story = get_character_story(c.id)
            f.write(f"=== {c.name}的人生故事：\n")
            f.write(f"Biography:\n {json.dumps(c.runtime.snapshot(), indent=2, ensure_ascii=False)}\n")
            f.write("\n\n".join(story))
            f.write('\n\n')

    society_snapshot  = society.last_snapshot()
    with open('./society_snapshot.txt', 'w') as f:
       f.write(f"Society Snapshot:\n {json.dumps(society_snapshot, indent=2, ensure_ascii=False)}")

    # for story in history_events:
    #     print(story.description())


