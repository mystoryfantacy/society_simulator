from state_machine import state_runtime
from .story_generator import StoryGenerator

class Action:
    def __init__(self, character, domain, transition):
        self.character = character
        self.domain = domain
        self.transition: state_runtime.RuntimeContext.Transition = transition
        self.available = True
        self.done = False

    def __repr__(self) -> str:
        return f"Action({self.character.name}, {self.domain}, {self.transition.transition.event}->{self.transition.transition.emit})"

class ExecutingEvent:
    def __init__(self, event, candidates=[], result='Success', event_by_role={}) -> None:
        self.event = event
        self.candidates = candidates
        self.event_by_role = event_by_role
        self.result = result
        self.done = False

    @property
    def is_composite(self):
        return self.event_by_role

    @classmethod
    def simple(cls, event, candidates, result):
        return cls(event, candidates=candidates, result=result)

    @classmethod
    def composite(cls, event, event_by_role, result):
        return cls(event, event_by_role=event_by_role, result=result)

class StoryEvent:
    """
    struct Event: event, trigger, actions, args=[], kwargs={}, positioned_actors=[], candidate_actors=[]
    """
    def __init__(self, 
                 event="",
                 actions=[],
                 positioned_actors=[],
                 candidate_actors=None,
                 trigger=None,
                 args=[],
                 kwargs={},
                 priority=1,
                 msg="",
                 title=""
                 ) -> None:
        self.event = event
        self.trigger = trigger
        self.actions = actions
        self.args = args
        self.kwargs = kwargs
        self.positioned_actors = positioned_actors
        self.candidate_actors = candidate_actors # None表示从所有角色中选择
        self.priority = priority
        self.msg = msg
        self.title = title
        self.story = None
        self.writting_task = None

    def description(self):
        try:
            subject = [p.name for p in self.positioned_actors]
            
            res = f"- 事件：{self.msg}"
            if subject:
                res += f" - 主要人物：{subject}"
            if self.candidate_actors:
                involved = [p.name for p in self.candidate_actors]
                res += f" - 相关人物：{involved}"
            if self.writting_task:
                res += "\n   故事概要：" + self.writting_task.short_story()
        except Exception as e:
            print("Event:", self.event)
            print("positioned:", self.positioned_actors)
            print("candidates:", self.candidate_actors)
            raise e
        return res
    
    def ai_writting(self):
        if self.writting_task is None:
            return None
        self.story = self.writting_task.ai_writting()
        return self.story
    

    def make_and_save_story(self):
        if self.writting_task:
            self.story = self.writting_task.ai_writting()
            # import json

            # story = {
            #     '客观事件' : self.writting_task.short_story(),
            #     '人物命运' : self.writting_task.topic
            # }

            # self.story = json.dumps(story, ensure_ascii=False, indent=2)

            # characters = self.writting_task.assigned_roles.values()
            # StoryGenerator.save_story(self.story, characters, title=self.writting_task.storylet.title)

            # if self.writting_task.is_public:
            #     import random
            #     chars = list(self.writting_task.storylet_lib.system.characters.values())
            #     characters = random.sample(chars, 4)
            #     StoryGenerator.save_story(self.story, characters, title=self.writting_task.storylet.title)

        else:
            subject = [p.name for p in self.positioned_actors]
            characters = []

            res = f"{self.msg}"
            if subject:
                res += f"（主要人物：{subject}"
                characters += self.positioned_actors
            if self.candidate_actors:
                involved = [p.name for p in self.candidate_actors]
                res += f", 相关人物：{involved}）"
                characters += self.candidate_actors

            try:
                self.story = res
            except Exception as e:
                print("DebugInfo:", subject, res, self.positioned_actors, self.candidate_actors)
                raise e

            StoryGenerator.save_story(self.story, characters, title=self.title)

        return self.story

