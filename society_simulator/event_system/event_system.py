# event_system.py
import re
import yaml
import itertools
import random
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any

from data_models.models import Storylet, Character, RoleRequirement
from data_models.models import CharacterRelation, CharacterHistory
from story_generator.story_generator import StoryGenerator # We will create this file next
from story_generator.story_event import StoryEvent

from society.base import SocietySimulator

import logging
logger = logging.getLogger(__name__)

class Constraint(ABC):
    """约束检查基类"""

    @classmethod
    @abstractmethod
    def type_list(cls):
        return []

    @classmethod
    @abstractmethod
    def check(cls, system: 'EventSystem', storylet: Storylet, role_assign: Dict[str, Any], constraint: Dict[str, Any]) -> bool:
        """检查是否满足约束条件"""
        raise NotImplementedError

class EventSystem: # type: ignore
    def __init__(self, society: SocietySimulator, constraints: List[Constraint]):
        self.characters = society.persons
        self.story_generator = StoryGenerator()
        self.constraints = {}
        for constrain in constraints:
            for t in constrain.type_list():
                self.constraints[t] = constrain
        self.funcs = {}
        self.society = society

        self.deduplicate = False
        self.storylet_char_map = {}

        logger.info(f"total {len(self.characters)} characters")

    def update_characters(self, characters: List[Character]):
        self.characters = {c.id: c for c in characters}

    # =================================================================
    # 功能 1: 筛选角色可触发的事件
    # =================================================================
    def find_triggerable_storylets(self, storylets, character: Character) -> List[Storylet]:
        """
        Given a character, find all events they can potentially trigger.
        """
        triggerable_events = []
        char_history_events = {evt_id for hist in character.history for evt_id in hist.event}

        for event in storylets.values():
            if event.trigger_event:
                continue

            # 1. Check preconditions: state and event history
            # if event.key_state:
            matched = True
            for state in event.key_state:
                matched = False
                s = state.split(':')
                t = s[-1].split('/')[0]
                if t not in character.state:
                    continue
                
                if s[-1] != character.state[t].current:
                    continue

                for e in s[:-1]:
                    if e not in character.state[t].event:
                        break
                else:
                    matched = True
                    break

            if not matched:
                continue

            # A is the main role
            role_req = event.roles[0]
            # logger.info(f">> match event: {event.title}, {character.name} age. {character.age}")
            if self._is_character_match_for_role(character, role_req, event):
                triggerable_events.append(event)
        
        return triggerable_events

    def _is_character_match_for_role(self, character: Character, role_req: RoleRequirement, storylet: Storylet) -> bool:
        """Helper to check if a character meets the requirements of a single role."""
        if role_req.age_range:
            min_age, max_age = role_req.age_range
            if not (min_age <= character.age <= max_age):
                # logger.info(f"[{storylet.title}] {character.name} dose not match <{role_req.name}> age range requirement! ({character.age} not in {min_age}-{max_age})")
                return False

        if role_req.age_in:
            if character.age not in role_req.age_in:
                # logger.info(f"[{storylet.title}] {character.name} dose not match <{role_req.name}> age requirement! ({character.age} not in {role_req.age_in})")
                return False

        if role_req.status:
            matched = False
            for key_s in character.runtime.status_instances.values():
                key_s = key_s.position.status.full_path()
                for req_s in role_req.status:
                    if self.society.match_social_status(req_s, key_s):
                        matched = True
                        break
                if matched:
                    break
            if not matched:
                return False
            
        if role_req.state:
            matched = False
            for state in role_req.state:
                context, state_name = state.split(':')
                logger.info(f"[{storylet.title}] check {character.name} state {state}")
                require_match = True
                if context[0] == '!':
                    require_match = False
                    context = context[1:]

                if context in character.runtime.running_context:
                    if state_name in character.runtime.running_context[context].current_state.path.split('/'):
                        matched = True

                logger.info(f"[{storylet.title}] check {character.name} state {state}, require_match={require_match}, matched={matched}")
                for c_k, c_v in character.runtime.running_context.items():
                    logger.info(f" <{character.name}> {c_k}:{c_v.current_state.path}")

                if require_match and not matched:
                    return False
                if not require_match and matched:
                    return False
                matched = False

        return True

    # =================================================================
    # 功能 2: 为事件寻找匹配的角色
    # =================================================================
    def find_story_participants(self, storylet: Storylet, matched_characters: List[Character], candidate_characters: List[Character] = None) -> Optional[Dict[str, Character]]:
        """
        Given an event and a triggering character, find a valid set of participants.
        Returns a dictionary mapping role names to character objects if successful, else None.
        """
        if matched_characters:
            logger.info(f"find event participants of [{storylet.title}] for {matched_characters[0].name}")
        else:
            logger.info(f"find event participants of [{storylet.title}] for {candidate_characters[0].name} ...")


        matched_num = len(matched_characters)

        available_roles = storylet.roles[matched_num:]

        if candidate_characters is None:
            candidate_characters = self.characters.values()
        used_characters = [c.id for c in matched_characters]

        # Use backtracking/recursion to find a valid assignment
        initial_assignment = {storylet.roles[i].name : c for i,c in enumerate(matched_characters)}
        return self._find_participants_recursive(storylet, available_roles, candidate_characters, used_characters, initial_assignment)


    def _find_participants_recursive(
        self, 
        storylet: Storylet,
        roles_to_fill: List[RoleRequirement], 
        candidate_characters: List[Character],
        used_characters: List[str],
        current_assignment: Dict[str, Character]
    ) -> Optional[Dict[str, Character]]:
        """Recursively tries to fill roles and check constraints."""

        if not roles_to_fill: # Base case: all roles are filled
            if self._check_all_constraints(storylet, current_assignment):
                return current_assignment
            else:
                return None

        logger.info(f"Attempting to fill roles: {[r.name for r in roles_to_fill]} with {len(candidate_characters)} candidates, current assignment: {[f'{k}:{v.name}' for k,v in current_assignment.items()]}")

        role_to_fill = roles_to_fill[0]
        remaining_roles = roles_to_fill[1:]

        if not self.deduplicate:
            self.storylet_char_map = {}

        # Iterate through available characters for the current role
        for i, candidate_char in enumerate(candidate_characters):
            if candidate_char.id in used_characters:
                continue

            if candidate_char.runtime.participate_story_number() > 3:
                continue

            if candidate_char.runtime.is_end:
                continue

            if self.deduplicate:
                if storylet.id in self.storylet_char_map and candidate_char.id in self.storylet_char_map[storylet.id]:
                    continue

            if self._is_character_match_for_role(candidate_char, role_to_fill, storylet):
                new_assignment = current_assignment.copy()
                new_assignment[role_to_fill.name] = candidate_char
                
                result = self._find_participants_recursive(storylet, remaining_roles, candidate_characters, used_characters + [candidate_char.id], new_assignment)
                if result:
                    return result # Found a valid assignment

        # If the role is not required, we can try to proceed without filling it
        if not role_to_fill.require:
            result = self._find_participants_recursive(storylet, remaining_roles, candidate_characters, used_characters, current_assignment)
            if result:
                return result
            
        logger.info(f"No valid assignment found for role {role_to_fill.name}")

        return None # No valid assignment found from this path

    def _check_all_constraints(self, storylet: Storylet, assignment: Dict[str, Character]) -> bool:
        """Check if a complete assignment satisfies all event constraints."""
        for constraint in storylet.constraints:
            # if constraint.type == "relation":
            #     role_names = constraint.value['roles']
            #     # Ensure the roles in the constraint are actually filled
            #     if not all(r in assignment for r in role_names):
            #         continue

            #     char1 = assignment[role_names[0]]
            #     char2 = assignment[role_names[1]]
                
            #     # Check 'is_not' constraint
            #     if 'not' in constraint.value:
            #         for rel in char1.relations:
            #             if rel.target_id == char2.id and rel.relation_type in constraint.value['not']:
            #                 return False # Found a forbidden relation

            #     # Check 'is' constraint
            #     if 'is' in constraint.value:
            #         found_relation = False
            #         for rel in char1.relations:
            #             if rel.target_id == char2.id and rel.relation_type in constraint.value['is']:
            #                 found_relation = True
            #                 break
            #         if not found_relation:
            #             return False # A required relation is missing
            if constraint.type in self.constraints:
                constraint_cls = self.constraints[constraint.type]
                result = constraint_cls.check(self, storylet, assignment, constraint)
                if True: # Debug
                    assign_info = { r:c.name for r,c in assignment.items() }
                    s = f"Check Constraint with {constraint_cls.__name__}:\n Storylet={storylet.id} {storylet.title},\n constarint={constraint},\n role_assign={assign_info}"
                    s += f"\n Result: {result}"
                    logger.info(s)
                if not result:
                    return False
            else:
                raise ValueError(f"unknown constraint type {constraint.type}")
        return True

    # =================================================================
    # 功能 3: 执行事件
    # =================================================================
    def execute_event(self, event: Storylet, assigned_roles: Dict[str, Character], topic, is_public=False):
        """
        Processes an event with its participants: generates a story and updates character states.
        """
        print(f"\n--- Executing Event: {event.title} ---")

        options = {}
        for k,v in event.options.items():
            print(f"- {k}: {event.options[k]}")
            if isinstance(v, list):
                options[k] = random.choice(v)
            elif isinstance(v, str):
                options[k] = self.funcs[v]()
            else:
                raise ValueError("invalid options value")

        # 1. Generate prompt from template
        requirements, final_prompt = self._generate_prompt(event, assigned_roles, options)
        print("\n[Generated Prompt for AI]")
        print(final_prompt)

        # 2. Generate story (mocked)
        story = self.story_generator.generate_story(final_prompt, requirements, assigned_roles, topic)
        print("\n[Generated Story]")
        print(story)

        # 3. Update character states
        # self._update_character_states(event, assigned_roles, options)
        # print("\n[Character States Updated]")
        # for char in assigned_roles.values():
        #      print(f"- {char.name}: Tags={char.tags}, Relations={[r.dict() for r in char.relations]}")

        if is_public:
            chars = random.sample(list(self.characters.values()), 6)
            exclude_char = [c.id for c in assigned_roles.values()]
            chars = [c for c in chars if c.id not in exclude_char ]
            
            self.story_generator.publish_story(story['story'], chars)

        print("--- Event Execution Finished ---")
        return story

    def _process_template_text(self, template, assigned_roles, options={}):

        # logger.info(f"==== origin template:\n {template}")

        # Handle optional blocks: <?roles.B>...</roles.B>
        def handle_optional(match):
            role_name = match.group(1)
            content = match.group(2)
            return content if role_name in assigned_roles else ""
        
        template = re.sub(r'<\?roles\.(\w+)>(.*?)</roles\.\1>', handle_optional, template, flags=re.DOTALL)
        
        # Handle variable substitution: ${roles.A.name}
        def handle_variable(match):
            role_name = match.group(1)
            attribute = match.group(2)
            if role_name in assigned_roles:
                character = assigned_roles[role_name]
                return str(getattr(character, attribute, f"<{attribute} not found>"))
            return ""

        processed_template = re.sub(r'\$\{roles\.(\w+)\.(\w+)\}', handle_variable, template)

        # Handle option substitution: ${options.variable}
        def handle_option(match):
            option_name = match.group(1)
            if option_name not in options:
                raise ValueError(f"Unknown option: {option_name}")
            return str(options.get(option_name))
        
        processed_template = re.sub(r'\$\{options\.(\w+)\}', handle_option, processed_template)

        # logger.info(f"=== processed template:\n {processed_template}")

        return processed_template.strip()
        

    def _generate_prompt(self, event: Storylet, assigned_roles: Dict[str, Character], options: Dict[str, Any]) -> str:
        """Fills the prompt template with character data."""
        template = event.prompt.template

        processed_template = self._process_template_text(template, assigned_roles, options)

        # Combine everything into the final prompt
        requirements_str = "\n".join(f"- {r}" for r in event.prompt.requirements)
        # final_prompt = f"写作要求:\n{requirements_str}\n\n故事背景:\n{processed_template}"
        return requirements_str, processed_template
    
    def make_short_story(self, event, assigned_roles, options={}, is_public=True):
        story = self._process_template_text(event.short_story, assigned_roles, options)
        return story.replace('\n', ' ')

    def signoff_storylet(self, storylet, assigned_roles):
        self._update_character_states(storylet, assigned_roles, {})

    def _update_character_states(self, event: Storylet, assigned_roles: Dict[str, Character], options: Dict[str, Any]):
        """Applies the event's effects to the participating characters."""

        def handle_option(match):
            option_name = match.group(1)
            if option_name not in options:
                raise ValueError(f"Unknown option: {option_name}")
            return str(options.get(option_name))

        def parse_value(v):
            return re.sub(r'\$\{options\.(\w+)\}', handle_option, v)

        for effect in event.effects:

            if effect.type == 'action':
                assert isinstance(effect.value, dict)
                for act in effect.value['action']:
                    for r in effect.value['target']:
                        c = assigned_roles.get(r, None)
                        if c:
                            logger.info(f"kill character {c.name}")
                            c.runtime.react_to_action(act)
            elif effect.type == 'tags':
                for t in effect.value['tags']:
                    for r in effect.value['roles']:
                        c = assigned_roles.get(r, None)
                        if c:
                            c.runtime.tags.append(t)


    def find_storylet_by_event(self,  storylets,  event: StoryEvent):
        trigger_event = event.event
        logger.info(f"find storylet for event {trigger_event}")
        matched_storylet = []

        storylets = list(storylets.values())
        random.shuffle(storylets)

        for storylet in storylets:
            if trigger_event not in storylet.trigger_event:
                continue

            # A is the main role
            matched = True
            for i in range(len(event.positioned_actors)):
                character = event.positioned_actors[i]
                role_req = storylet.roles[i]
                # logger.info(f">> match event: {storylet.title} role: {i}-{role_req.name} {character.name} age {character.age}")
                if not self._is_character_match_for_role(character, role_req, storylet):
                    matched = False
                    break
            
            if matched:
                matched_storylet.append(storylet)

        for storylet in matched_storylet:
            role_assignment = self.find_story_participants(storylet, event.positioned_actors, event.candidate_actors)
            if role_assignment:
                return storylet, role_assignment
        
        return None, {}

    def make_random_event(self, storylet_lib):
        res = None

        self.deduplicate = True
        self.storylet_char_map = {}

        for c in self.characters.values():
            if c.runtime.participate_story_number() > 2:
                continue
            if c.runtime.is_end:
                continue

            storylets = self.find_triggerable_storylets(storylet_lib, c)
            logger.info(f"find {len(storylets)} storylets for {c.name}")
            random.shuffle(storylets)
            for storylet in storylets:
                if self.deduplicate:
                    if storylet.id in self.storylet_char_map:
                        if c.id in self.storylet_char_map[storylet.id]:
                            continue

                assigned_roles = self.find_story_participants(storylet, [c])
                if assigned_roles:
                    # res.append((storylet, assigned_roles))
                    res = (storylet, assigned_roles)
                    if self.deduplicate:
                        if storylet.id not in self.storylet_char_map:
                            self.storylet_char_map[storylet.id] = []
                        for r in assigned_roles.values():
                            self.storylet_char_map[storylet.id].append(r.id)
                    break
            if res:
                yield res
            res = None

        self.deduplicate = False
        self.storylet_char_map = {}

        # return res