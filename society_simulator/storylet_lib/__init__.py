from typing import List, Dict, Optional, Any

from data_models.models import Storylet, Character
from story_generator.story_event import StoryEvent


import logging
logger = logging.getLogger(__name__)

class StoryletLibrary:
    def __init__(self, storylets, event_system):
        self.storylets = {e.id: e for e in storylets}
        self.system = event_system
        logger.info(f"total {len(self.storylets)} storylets")

    def find_storylet_by_event(self, event: StoryEvent):
        return self.system.find_storylet_by_event(self.storylets, event)

    def find_triggerable_storylets(self, character: Character) -> List[Storylet]:
        return self.system.find_triggerable_storylets(self.storylets, character)
    
    def make_short_story(self, event, assigned_roles, options={}, is_public=True):
        return self.system.make_short_story(event, assigned_roles, options, is_public)
    
    def make_random_event(self):
        return self.system.make_random_event(self.storylets)
    
    def execute_event(self, event: Storylet, assigned_roles: Dict[str, Character], topic, is_public=False):
        return self.system.execute_event(event, assigned_roles, topic, is_public)
    
    def find_story_participants(self, storylet: Storylet, matched_characters: List[Character], candidate_characters: List[Character] = None) -> Optional[Dict[str, Character]]:
        return self.system.find_story_participants(storylet, matched_characters, candidate_characters)