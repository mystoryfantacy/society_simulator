import yaml
import os

from event_system.event_system import EventSystem, Constraint, StoryletLibrary
from data_models.models import Storylet, Character, CharacterState, CharacterHistory

import logging

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_path(file_name):
    return os.path.join(BASE_DIR, file_name)

def load_yaml_file(file_path: str):
    with open(file_path, 'r', encoding='utf-8') as f:
        # 加载YAML数据
        yaml_data = yaml.safe_load(f)
        # 将数据存入字典
        return yaml_data

def load_events(event_file):
    events_data = load_yaml_file(event_file)
    category = events_data['category']
    raw_events = events_data['events']
    for i,e in enumerate(raw_events):
        e['id'] = category + '-' + str(i)
    return raw_events


class CoreStoryController:
    def __init__(self, world_clock, event_system):

        storylets = load_events(get_path('core_storylet_1.yaml'))

        self.storylets = [ Storylet(**e) for e in storylets ]

        self.world_clock = world_clock

        self.event_system = event_system

        self.event_map = {
            'find_exception': [],
            'talk_exception' : [],
            'study_exception' : [],
            'use_exception' : [],
            'improve_ability' : [],
            'find_truth' : [],
            'argue' : [],
            'crashed' : []
        }

        for s in self.storylets:
            if s.title in self.event_map:
                self.event_map[s.title].append(s)
            else:
                raise ValueError("Unknown core storylet")
            
        self.event_stat = {
            'find_exception': 0,
            'talk_exception' : 0,
            'study_exception' : 0,
            'use_exception' : 0,
            'improve_ability' : 0,
            'find_truth' : 0,
            'argue' : 0,
            'crashed' : 0
        }

        self.stage = 'STAGE0'

    def get_active_storyevents(self):
        if self.world_clock.this_year() < 10:
            return []
         
        if self.stage == 'STAGE0':
            slib = StoryletLibrary(self.event_map['find_exception'], self.event_system)

            story_events = []
            for s,r in slib.make_random_event():
                self.event_system.signoff_storylet(s, r)
                self.event_stat[s.title] += 1
                story_events.append((s,r))
                if len(story_events) >= 3:
                    break

            self.stage = 'STAGE1'
            return story_events
        
        elif self.stage == 'STAGE1':
            events = []
            if self.event_stat['find_exception'] < 5:
                events += self.event_map['find_exception']
            
            if self.event_stat['talk_exception'] < 5:
                events += self.event_map['talk_exception']

            slib = StoryletLibrary(events, self.event_system)

            story_events = []
            for s,r in slib.make_random_event():
                logger.warning(f"get {s.title} for {[c.name for c in r.values()]}")
                self.event_system.signoff_storylet(s, r)
                self.event_stat[s.title] += 1
                story_events.append((s,r))
                if len(story_events) >= 5:
                    break

            if self.event_stat['find_exception'] > 3 and self.event_stat['talk_exception'] >= 5:
                self.stage = 'STAGE2'
            return story_events

        elif self.stage == 'STAGE2':
            events = []
            if self.event_stat['study_exception'] < 4:
                events += self.event_map['study_exception']

            slib = StoryletLibrary(events, self.event_system)

            story_events = []
            for s,r in slib.make_random_event():
                self.event_system.signoff_storylet(s, r)
                self.event_stat[s.title] += 1
                story_events.append((s,r))
                if len(story_events) >= 5:
                    break

            if self.event_stat['study_exception'] >= 4:
                self.stage = 'STAGE3'
            return story_events

        elif self.stage == 'STAGE3':
            events = []
            if self.event_stat['use_exception'] < 2:
                events += self.event_map['use_exception']

            slib = StoryletLibrary(events, self.event_system)
            story_events = []
            for s,r in slib.make_random_event():
                self.event_system.signoff_storylet(s, r)
                self.event_stat[s.title] += 1
                story_events.append((s,r))
                if len(story_events) >= 3:
                    break

            if self.event_stat['use_exception'] >= 2:
                self.stage = 'STAGE4'
            return story_events

        elif self.stage == 'STAGE4':
            events = []
            if self.event_stat['improve_ability'] < 5:
                events += self.event_map['improve_ability']

            slib = StoryletLibrary(events, self.event_system)
            story_events = []
            for s,r in slib.make_random_event():
                self.event_system.signoff_storylet(s, r)
                self.event_stat[s.title] += 1
                story_events.append((s,r))
                if len(story_events) >= 2:
                    break

            if self.event_stat['improve_ability'] >= 5:
                self.stage = 'STAGE5'
            return story_events

        elif self.stage == 'STAGE5':
            events = []
            if self.event_stat['find_truth'] < 2:
                events += self.event_map['find_truth']

            slib = StoryletLibrary(events, self.event_system)
            story_events = []
            for s,r in slib.make_random_event():
                self.event_system.signoff_storylet(s, r)
                self.event_stat[s.title] += 1
                story_events.append((s,r))
                if len(story_events) >= 2:
                    break

            if self.event_stat['find_truth'] >= 2:
                self.stage = 'STAGE6'
            return story_events

        elif self.stage == 'STAGE6':
            events = []

            if self.event_stat['find_truth'] < 6:
                events += self.event_map['find_truth']

            if self.event_stat['argue'] < 5:
                events += self.event_map['argue']

            slib = StoryletLibrary(events, self.event_system)
            story_events = []
            for s,r in slib.make_random_event():
                self.event_system.signoff_storylet(s, r)
                self.event_stat[s.title] += 1
                story_events.append((s,r))
                if len(story_events) >= 4:
                    break

            if self.event_stat['argue'] >= 4 and self.event_stat['find_truth'] >= 6:
                self.stage = 'STAGE7'
            return story_events

        elif self.stage == 'STAGE7':
            # 世界崩溃
            return None

        return []
