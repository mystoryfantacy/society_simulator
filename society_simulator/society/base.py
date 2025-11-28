
from typing import List, Dict
import random
from .parse_social_status import StatusMap, SocialStatus
from data_models.models import Storylet, Character, CharacterState, CharacterHistory

from state_machine import builtin_schema
from state_machine import state_runtime
from story_generator.story_event import Action, StoryEvent

from life_path.life_path import life_path

import logging

logger = logging.getLogger(__name__)

class WorldClock:
    def __init__(self, end_year = None) -> None:
        self.year = 0
        self.end_year = end_year

    def tick_1y(self):
        self.year += 1
        if self.year == self.end_year:
            return False
        return self.year
    
    def this_year(self):
        return self.year

class CharacterRuntime:
    class StepTmpData:
        def __init__(self):
            self.actions = []
            self.trigger_story_events = []
            self.participate_storys = []
            self.executing_event = []

    class StepStateData:
        def __init__(self):
            self.status_instances = {}
            self.state = {}

        def serialize(self):
            return ""

    def __init__(self, character: Character, society: 'SocietySimulator'):
        self.character = character
        self.society = society
        self.character.age = 0
        self.character.runtime = self
        # self.society.add_person(self.character)
        # edu_work_schema = builtin_schema.edu_and_work_schema
        # self.edu_work_context = state_runtime.RuntimeContext(edu_work_schema)
        # self.edu_work_context.vars['character'] = character
        life_schema = builtin_schema.life_schema
        self.life_context = state_runtime.RuntimeContext(life_schema)
        self.life_context.vars['character'] = character

        self.running_context = {}
        self.event_record = {}
        self.actioned = False
        self.is_end = False

        # start at the very beginning
        self.running_context['LifeStatus'] = self.life_context

        # self.participate_event = []
        # self.executing_event = []
        self.status_instances: Dict[int, SocialStatusInstance] = {}
        self.step_data = CharacterRuntime.StepTmpData()

        self.tags = []

        self.life_path = random.choice(life_path)

        self.history = []

    @classmethod
    def bind(cls, character, society):
        cls(character, society)
        return character
    
    def get_current_life_node(self):
        if self.character.age > len(self.life_path) + 2 or self.character.age <= 1:
            return None
        # print(self.life_path)
        res = self.life_path[self.character.age - 2]
        # res['theme'] = self.life_path['theme']
        return res

    def participate_story_number(self):
        return len(self.step_data.participate_storys)
    
    def archive_state(self):
        state = {}
        for k,v in self.running_context.items():
            v = self.running_context[k]
            state[k] = v.current_state.path
        status = []
        for k,v in self.status_instances.items():
            status.append(v.id)
        self.history.append({
            'year': self.society.this_year(),
            'age': self.character.age,
            'state': state,
            'status': status
        })

    def kill(self):
        if not self.running_context['LifeStatus'].is_final:
            self.is_end = self.running_context['LifeStatus'].react_to_event('kill')

    def react_to_action(self, act):
        if act == 'kill':
            self.kill()

    def update_1y(self):
        if self.is_end:
            return
        
        if self.character.age >= 25:
            self.kill()
            return
        
        transitions = self.get_random_transitions()

        for k,t in transitions.items():
            self.handle(k, t)
            for event in t.transition.emit:
                if event == 'LIFE::get_born':
                    story_event = StoryEvent(
                        event="get_born",
                        positioned_actors=[self.character],
                        msg="出生"
                    )
                    self.society.append_story_event(story_event)

        if self.running_context['LifeStatus'].is_final:
            self.is_end = True
            return

        self.character.age += 1
        self.actioned = True
        return
    
    def end_turn(self):
        self.actioned = False
        self.clear()

    def handle(self, context_name, event):
        if context_name not in self.running_context:
            logger.warning(f"{context_name} is not found!")
            return None, None, []

        v = self.running_context[context_name]
        logger.info(f"handle {self.character.name}::{context_name}::{event.transition} ...")
        v.handle(event)

        self.character.state[context_name] = v.current_state.path

    def get_all_trasitions(self):
        res = {}
        for k,v in self.running_context.items():
            res[k] = v.get_all_transitions()
        return res

    def get_random_transitions(self):
        res = {}
        for k,v in self.running_context.items():
            res[k] = v.get_random_transition()
        return res

    def clear(self):
        self.step_data = CharacterRuntime.StepTmpData()

    def snapshot(self) -> Dict:
        return {
            'name': self.character.name,
            'age': self.character.age,
            'gender': self.character.gender,
            'status_instances': [r.serialize() for r in self.status_instances.values()],
            'state': self.character.state,
            'history': self.history
        }
    
    def assign_status(self, instance: 'SocialStatusInstance'):
        self.status_instances[instance.id] = instance

    def remove_status(self, instance_id: int):
        if instance_id in self.status_instances:
            del self.status_instances[instance_id]

    # def append_story_event(self, story_event):
    #     self.step_data.executing_event.append(story_event)

    def append_participate_story(self, storylet):
        self.step_data.participate_storys.append(storylet)

    def assign_life_topic(self):
        topic = self.get_current_life_node()
        if topic is None: 
            logger.warning(f"{self.character.name} has no topic at age {self.character.age}")
            return
        event_main = None
        event_normal = None
        topic_num = 100
        for event in self.step_data.participate_storys:
            if not event.writting_task:
                continue
            if not event.writting_task.assigned_roles:
                continue
            if event.writting_task.assigned_roles['A'] == self.character:
                if len(event.writting_task.topic) < topic_num:
                    event_main = event
                    topic_num = len(event.writting_task.topic)
            else:
                for k,c in event.writting_task.assigned_roles.items():
                    if c == self.character:
                        if len(event.writting_task.topic) < topic_num:
                            event_normal = event
                            topic_num = len(event.writting_task.topic)
                        break

        if event_main:
            event_main.writting_task.topic[self.character.name] = topic
        elif event_normal:
            event_normal.writting_task.topic[self.character.name] = topic
        else:
            logger.warning(f"there is no event for {self.character.name} at age {self.character.age} to talk about topic {topic}")

class SocialStatusInstance:
    current_idx = 1
    def __init__(self, person, position):
        self._id = SocialStatusInstance.current_idx
        SocialStatusInstance.current_idx += 1
        # self.social_status = social_status
        self.position = position
        # self.group = group
        self.level = 0
        self.exp = 0 # 在这个status得到的经验
        self.index = 0  # 加入 group 的次序
        # self.organization_id = None
        # self.group_id = None
        if isinstance(person, SocialStatusInstance):
            self.person = person.person
            self.level = person.level
            self.exp = person.exp
        else:
            self.person = person

    @property
    def id(self):
        return self._id

    def serialize(self):
        data = {
            'id': self.id,
            'person': self.person.id,
            'organization': self.position.group.organization.id,
            'group': self.position.group.name,
            'position': self.position.name, # 实际无用
            'level': self.level,
            'exp': self.exp,
            'index': self.index
        }
        return data


class PersonCollection:
    def __init__(self):
        self.persons = []

    def shuffle(self):
        random.shuffle(self.persons)

    def cut(self, n):
        res = self.persons[0:n]
        self.persons = self.persons[n:]
        return res

    def add(self, persons):
        if isinstance(persons, list):
            self.persons.extend(persons)
        else:
            self.persons.append(persons)

    def __len__(self):
        return len(self.persons)



class OrganizationFactory:
    """机构工厂：通过类的 category 字段注册"""
    _registry = {}

    @classmethod
    def register(cls, category):
        """注册类：从类的 category 字段自动提取 key"""
        def wrapper(subclass):
            # category = getattr(subclass, "category", None)
            # if not category:
            #     raise ValueError(f"Class {subclass.__name__} must define a 'category' attribute to register.")
            cls._registry[category] = subclass
            return subclass

        return wrapper

    @classmethod
    def create(cls, category, society, *args, **kwargs):
        """根据 category 创建机构实例"""
        if category not in cls._registry:
            raise ValueError(f"Unknown organization category: {category}")
        org_class = cls._registry[category]
        # society = kwargs.get('society', None)
        # if society is None:
        #     raise ValueError(f"Require a society object bound to this organization.")
        # org_class.category = category
        org = org_class(society, category, *args, **kwargs)

        return org

    @classmethod
    def available_categories(cls):
        """列出所有已注册机构类型"""
        return list(cls._registry.keys())


class Organization:
    class Position:
        current_idx = 0
        def __init__(self, name, social_status, group, limit, display_name=''):
            self._id = Organization.Position.current_idx
            Organization.Position.current_idx += 1

            self.name = name
            self.display_name = display_name if display_name else name
            self.group = group
            self.status = social_status
            social_status.open_positions[self._id] = self

            self.limit = limit
            self.instances = {}

        def serialize(self):
            data = {
                'status': self.status.full_path(),
                'limit': self.limit,
                'id': self._id,
                # 'instances': [inst.serialize() for inst in self.instances.values()]
            }
            return data

        def add_person(self, person: Character):
            if len(self.instances) >= self.limit:
                raise ValueError(f"职位 {self.status.full_path()} 已满")
            instance = SocialStatusInstance(person, self)
            self.instances[person.id] = instance
            person.runtime.assign_status(instance)
            self.status.instances[instance.id] = instance

            if len(self.instances) >= self.limit:
                del self.status.open_positions[self._id]

            return instance
        
        def add_persons(self, persons):
            if len(self.instances) + len(persons) > self.limit:
                raise ValueError(f"职位 {self.status.full_path()} 空位不足")
            
            # logger.info(f"add {len(persons)} persons into position {self.name} !!")

            for p in persons:
                instance = SocialStatusInstance(p, self)
                if isinstance(p, SocialStatusInstance):
                    p = p.person
                self.instances[p.id] = instance
                p.runtime.assign_status(instance)
                self.status.instances[instance.id] = instance

            if len(self.instances) >= self.limit:
                del self.status.open_positions[self._id]
            # logger.info(f"instance number is {len(self.instances)}")

        def remove_person(self, person: Character):
            if person.id in self.instances:
                instance = self.instances.pop(person.id)
                person.runtime.remove_status(instance.id)
                del self.status.instances[instance.id]

                if len(self.instances) < self.limit:
                    self.status.open_positions[self._id] = self

        def clear(self):
            persons = [inst.person for inst in self.instances.values()]
            for p in persons:
                self.remove_person(p)

        def open_number(self):
            return self.limit - len(self.instances)
        
        def empty(self):
            return len(self.instances) == 0

    class Group:
        def __init__(self, name, gtype, org):
            self.type = gtype
            self.name = name
            self.level = 0
            self.organization = org
            self.positions = {}
            # self.social_status = {
            #     'position_name': Organization.Position()
            # }

        def serialize(self):
            data = {
                'name': self.name,
                'type': self.type,
                'level': self.level,
                'positions' : {
                    pos_name: pos.serialize() for pos_name, pos in self.positions.items()
                }
            }
            return data
        
        def handle_died_person(self):
            died_person = []
            alive_person = []
            for k,v in self.positions.items():
                died = []
                for p in v.instances.values():
                    if p.person.runtime.is_end:
                        died.append(p.person)
                    else:
                        alive_person.append(p.person)
                for p in died:
                    v.remove_person(p)
                died_person.extend(died)
            for p in died_person:
                story_event = StoryEvent(
                    event="died",
                    positioned_actors=[p],
                    candidate_actors=alive_person,
                    msg="去世"
                )
                self.organization.society.append_story_event(story_event)

    def __init__(self, name, society, category):
        self.society = society
        self.category = category
        self.name = name
        self.group = {}

    def serialize(self):
        data = {
            'name': self.name,
            'category': self.category,
            'groups': {group_name: group.serialize() for group_name, group in self.group.items()}
        }
        return data
    
    @property
    def id(self):
        return f"{self.category}/{self.name}"

    def add_group(self, name, gtype):
        self.group[name] = Organization.Group(name, gtype)

    def add_position(self, name: str, status: SocialStatus, limit: int = 1):
        self.positions[name] = Organization.Position(name, status, limit)

    def assign(self, person: Character, group_name: str, position_name: str):
        position = self.group[group_name].positions[position_name]
        return position.add_person(person)

    def remove(self, person: Character, group_name: str, position_name: str):
        position = self.group[group_name].positions[position_name]
        position.remove_person(person)

    def get_all_instances(self):
        all_instances = []
        for group_name, group in self.group.items():
            for position_name, position in group.positions.items():
                # logger.info(f"Instance number of {position_name} is {len(position.instances)} !")
                all_instances.extend(position.instances.values())
        return all_instances

    def get_relation(self, char_a, char_b):
        relations = []
        return relations


class School(Organization):
    def __init__(self, name, society, category):
        super().__init__(name, society, category)
        self.grade_num = 0
        self.class_num = 0
        self.student_pos_num = 10
        self.teacher_pos_num = 2
        self.staff_group = Organization.Group('staff', 'staff', self)
        self.staff_group.positions = {
            'teaching-teamleader' : Organization.Position('teaching-teamleader', self.society.get_status(self.category + '/teaching-teamleader'), self.staff_group, 2, display_name="教学组长"),
            'academic-director' : Organization.Position('academic-director', self.society.get_status(self.category + '/academic-director'), self.staff_group, 1, display_name="教务主任"),
            'vice-principal' :  Organization.Position('vice-principal', self.society.get_status(self.category + '/vice-principal'), self.staff_group, 1, display_name="副校长"),
            'principal' :  Organization.Position('principal', self.society.get_status(self.category + '/principal'), self.staff_group, 1, display_name="校长")
        }
        self.group['staff'] = self.staff_group

    @classmethod
    def _get_relation(cls, pos_a, pos_b):
        org_a = pos_a['organization']
        org_b = pos_b['organization']
        group_a = pos_a['group']
        group_b = pos_b['group']
        pos_a = pos_a['name']
        pos_b = pos_b['name']

        # 同事
        if org_a != org_b:
            return None
        if group_a == group_b:
            if pos_a in ['student'] and pos_b in ['student']:
                return '同学'
            if pos_a in ['student'] and pos_b in ['teacher']:
                return '学生'
            if pos_a in ['teacher'] and pos_b in ['student']:
                return '老师'
        
        if pos_a in ['student'] or pos_b in ['student']:
            return None
        
        position_order = {
            'teacher' : 0,
            'teaching-teamleader' : 1,
            'academic-director' : 2,
            'vice-principal': 3,
            'principal': 4
        }

        order1 = position_order[pos_a]
        order2 = position_order[pos_b]

        if order1 < order2:
            return '下属'
        if order1 > order2:
            return '领导'
        return '同事'
    
    @classmethod
    def get_relation(cls, char_a, char_b):
        relations = []
        for a in char_a.runtime.status_instances.values():
            pos_a = {}
            pos_a['organization'] = a.position.group.organization.id
            logger.info(f"pos_a={pos_a['organization']}")
            if not pos_a['organization'].startswith('/edu_research/school/'):
                logger.error(f"pos_a={pos_a['organization']} is not startswith '/edu_research/school/'")
                continue
            pos_a['group'] = a.position.group.name
            pos_a['name'] = a.position.name
            
            for b in char_b.runtime.status_instances.values():
                pos_b = {}
                pos_b['organization'] = b.position.group.organization.id
                logger.info(f"pos_b={pos_b['organization']}")
                if not pos_b['organization'].startswith('/edu_research/school/'):
                    continue
                pos_b['group'] = b.position.group.name
                pos_b['name'] = b.position.name

                relation = cls._get_relation(pos_a, pos_b)

                logger.info(f"pos_a={pos_a}, pos_b={pos_b}, relation={relation}")

                if relation:
                    relations.append(relation)
        return relations

    def get_staff_person(self, position):
        return self.staff_group.positions[position].instances
    
    def get_staff_position(self, position):
        return self.staff_group.positions[position]

    def _init_grade_class(self, grade_num, class_num):
        self.grade_num = grade_num
        self.class_num = class_num
        for grd in range(grade_num):
            for c in range(class_num):
                self._make_class_group(grd + 1, c + 1)

    def _make_class_group(self, grade_id, class_id):
        name = f"g{grade_id}_c{class_id}"
        g = Organization.Group(name, 'class', self)
        g.positions = {
            'teacher': Organization.Position('teacher', self.society.get_status(self.category + '/teacher'), g, self.teacher_pos_num, display_name="老师"),
            'student': Organization.Position('student', self.society.get_status(self.category + '/student'), g, self.student_pos_num, display_name="学生")
        }
        self.group[name] = g
    
    def get_persons_at_position(self, grade_id, class_id, position):
        gname = f"g{grade_id}_c{class_id}"
        inst = self.group[gname].positions[position].instances
        # logger.info(f"get {len(inst)} persons from {gname} at pos {position}")
        return inst
    
    def add_persons_at_position(self, grade_id, class_id, position, persons):
        gname = f"g{grade_id}_c{class_id}"
        pos = self.group[gname].positions[position]
        # inst = pos.instances
        # if len(inst) + len(persons) > pos.limit:
        #     return False
        # for p in persons:
        #     pos.add_person(p)
        if len(persons) > 0:
            logger.info(f"add {len(persons)} persons to {gname} pos {position}")
        pos.add_persons(persons)
        return True
    
    def clear_position(self, grade_id, class_id, position):
        gname = f"g{grade_id}_c{class_id}"
        self.group[gname].positions[position].clear()


    def _update_1y(self, subclass):

        for g in self.group.values():
            g.handle_died_person()

        grade_id = self.grade_num
        tmp_teachers = []
        tmp_students = []

        # update graduate class
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')

            tmp_teachers += list(teachers.values())

            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            tmp_students += students

            if teachers or students:
                story_event = StoryEvent(
                    event=f"graduated_from_{subclass.category_name}",
                    positioned_actors=[],
                    candidate_actors=students + teachers,
                    msg=f"从 {subclass.category_name} 毕业了！"
                )
                self.society.append_story_event(story_event)

            self.clear_position(grade_id, i, 'teacher')
            self.clear_position(grade_id, i, 'student')
 
        # update grade 1-5
        for g in range(self.grade_num - 1, 0, -1):
            for i in range(1, self.class_num + 1):
                teachers = self.get_persons_at_position(g, i, 'teacher')
                students = self.get_persons_at_position(g, i, 'student')
                teacher_insts = list(teachers.values())
                teachers = [inst.person for inst in teachers.values()]
                students = [inst.person for inst in students.values()]

                if teachers or students:
                    story_event = StoryEvent(
                        event=f"upgrade_in_{subclass.category_name}",
                        positioned_actors=[],
                        candidate_actors=students + teachers,
                        msg=f"在 {subclass.category_name} 从{g}年级升到{g+1}年级"
                    )
                    self.society.append_story_event(story_event)

                self.clear_position(g, i, 'teacher')
                self.clear_position(g, i, 'student')
                # logger.info(f"g{g}_c{i} upgrade {len(teachers)} teachers, {len(students)} students")
                res = self.add_persons_at_position(g+1, i, 'teacher', teacher_insts) \
                      and self.add_persons_at_position(g+1, i, 'student', students)
                # add MessageEvent to person Events
                if not res:
                    raise RuntimeError("Fail to add person to position")

        # update grade 1
        i = 0
        cut_num = 0
        for t_id in range(len(tmp_teachers)):
            t = tmp_teachers[t_id]
            while i < self.class_num:
                if self.add_persons_at_position(1, i+1, 'teacher', [t]):
                    cut_num += 1
                    break
                else:
                    i += 1
            if i == self.class_num:
                break

        if cut_num > 0:
            story_event = StoryEvent(
                event="as_grade_1_teacher",
                positioned_actors=[],
                candidate_actors=[inst.person for inst in tmp_teachers[:cut_num]],
                msg="开始教一年级"
            )
            self.society.append_story_event(story_event)

            tmp_teachers = tmp_teachers[cut_num:]
        
        if tmp_teachers:
            # add Meesage of losing job to person events
            pass

        # logger.info(f"new students number of {subclass.__name__} is {len(subclass.new_students)}")

        new_students = subclass.new_students.cut(self.class_num * self.student_pos_num)

        tmp_classes = {}
        for stu_id in range(0, len(new_students)):
            class_id = (stu_id // 2) % self.class_num
            tmp_classes.setdefault(class_id + 1, []).append(new_students[stu_id])
        for cid, stu in tmp_classes.items():
            self.add_persons_at_position(1, cid, 'student', stu)
            teachers = self.get_persons_at_position(1, cid, 'teacher')
            teachers = [inst.person for inst in teachers.values()]
            story_event = StoryEvent(
                positioned_actors=stu,
                msg=f"今年开始上{subclass.category_name}",
                title=f"上{subclass.category_name}"
            )
            self.society.append_story_event(story_event)
            story_event = StoryEvent(
                event=f"go_to_{subclass.__name__}",
                positioned_actors=[stu[0]],
                candidate_actors=stu[1:] + teachers[0:1],
                msg=f"进入新的{subclass.category_name}"
            )
            self.society.append_story_event(story_event)

        # handle promtion、laidoff、resignation
        # 升职系统
        p0 = self.get_staff_position('principal')
        p1 = self.get_staff_position('vice-principal')
        p2 = self.get_staff_position('academic-director')
        p3 = self.get_staff_position('teaching-teamleader')

        # 增长经验
        for g in range(self.grade_num, 0, -1):
            for i in range(1, self.class_num + 1):
                teachers = self.get_persons_at_position(g, i, 'teacher')
                for t in teachers.values():
                    t.level += 1

        def increase_level(pos, value):
            for inst in pos.instances.values():
                inst.level += value
                # logger.info(f"{pos.name} level is {inst.level}")

        increase_level(p0, 0.6)
        increase_level(p1, 0.6)
        increase_level(p2, 0.7)
        increase_level(p3, 0.8)

        def promote(src_position_list, dst_pos):
            candidates = []
            for p in src_position_list:
                candidates.extend(list(p.instances.values()))
            random.shuffle(candidates)
            candidates = [inst for inst in candidates if inst.level >= 4]
            promoted_person = []
            while dst_pos.open_number() > 0 and len(candidates) > 0:
                person_inst = candidates[0]
                candidates.pop(0)
                person_inst.position.remove_person(person_inst.person)
                dst_pos.add_person(person_inst.person)
                promoted_person.append(person_inst.person)
            if promoted_person:
                src_pos = src_position_list[0]
                story_event = StoryEvent(
                    event="get_promoted",
                    positioned_actors=promoted_person,
                    candidate_actors=[inst.person for inst in candidates],
                    msg=f"升职加薪，从{src_pos.display_name}升为{dst_pos.display_name}"
                )
                self.society.append_story_event(story_event)
                # promotion event
 
        promote([p1], p0)
        promote([p2], p1)
        promote([p3], p2)
        teachers = [ g.positions['teacher'] for g in self.group.values() if 'teacher' in g.positions ]
        promote(teachers, p3)

        # 招聘新人
        for g in self.group.values():
            if 'student' not in g.positions:
                continue
            if 1 or not g.positions['student'].empty():
                open_num = g.positions['teacher'].open_number()
                new_teachers = subclass.human_resource.cut(open_num)
                for t in new_teachers:
                    g.positions['teacher'].add_person(t)

                if new_teachers:
                    story_event = StoryEvent(
                        event="become_teacher",
                        positioned_actors=[],
                        candidate_actors=new_teachers,
                        msg=f"成为{subclass.category_name}老师"
                    )
                    self.society.append_story_event(story_event)  

        # 设立 后备池 的概念，有上下级的组织之间通过 后备池 来连接，当需要补位的人选时，从后备池中选择。

        # handle graduated_students by upper scope
        subclass.graduated_students.add(tmp_students)



@OrganizationFactory.register('/edu_research/school/primary')
class PrimarySchool(School):

    category_name = "小学"

    # input
    new_students = None
    human_resource = None
    
    # output
    graduated_students = PersonCollection()
    promotion_channel = []

    def __init__(self, society, category, name):
        super().__init__(name, society, category)
        self._init_grade_class(4, 1)

    def _chunk_list(self, lst, size=3):
        """将列表 lst 按 size 一组分块"""
        return [lst[i:i + size] for i in range(0, len(lst), size)]

    def _sports_game(self, grade_id): # 运动会
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')
            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            random.shuffle(students)
            groups = self._chunk_list(students, 4)
            for g in groups:
                t = []
                if teachers:
                    t = [teachers[0]]
                    teachers.pop(0)
                story_event = StoryEvent(
                    event='participate_sports_day',
                    positioned_actors=[g[0]],
                    candidate_actors= g[1:] + t,
                    msg="参加学校运动会"
                )
                self.society.append_story_event(story_event)

    def _final_exam(self):
        grade_id = self.grade_num
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')
            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            random.shuffle(students)
            groups = self._chunk_list(students, 3)
            for g in groups:
                t = []
                if teachers:
                    t = [teachers[0]]
                    teachers.pop(0)
                story_event = StoryEvent(
                    event='final_exam',
                    positioned_actors=[g[0]],
                    candidate_actors= g[1:] + t,
                    msg="参加升学考试"
                )
                self.society.append_story_event(story_event)

    def make_random_story_event(self):
        self._final_exam() # grade 6
        self._sports_game(2) # grade 3

    def update_1y(self):
        self._update_1y(PrimarySchool)


@OrganizationFactory.register('/edu_research/school/middle')
class MiddleSchool(School):
    
    category_name = "中学"

    # input
    new_students = None
    human_resource = None
    
    # output
    graduated_students = PersonCollection()
    promotion_channel = []

    def __init__(self, society, category, name):
        super().__init__(name, society, category)
        self._init_grade_class(3, 1)

    def _chunk_list(self, lst, size=3):
        """将列表 lst 按 size 一组分块"""
        return [lst[i:i + size] for i in range(0, len(lst), size)]

    def _sports_game(self, grade_id): # 运动会
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')
            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            random.shuffle(students)
            groups = self._chunk_list(students, 4)
            for g in groups:
                t = []
                if teachers:
                    t = [teachers[0]]
                    teachers.pop(0)
                story_event = StoryEvent(
                    event='participate_sports_day',
                    positioned_actors=[g[0]],
                    candidate_actors= g[1:] + t,
                    msg="参加学校运动会"
                )
                self.society.append_story_event(story_event)

    def _final_exam(self):
        grade_id = self.grade_num
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')
            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            random.shuffle(students)
            groups = self._chunk_list(students, 3)
            for g in groups:
                t = []
                if teachers:
                    t = [teachers[0]]
                    teachers.pop(0)
                story_event = StoryEvent(
                    event='final_exam',
                    positioned_actors=[g[0]],
                    candidate_actors= g[1:] + t,
                    msg="参加升学考试"
                )
                self.society.append_story_event(story_event)

    def make_random_story_event(self):
        self._final_exam() # grade 6
        self._sports_game(1) # grade 3

    def update_1y(self):
        self._update_1y(MiddleSchool)


@OrganizationFactory.register('/edu_research/school/high')
class HighSchool(School):

    category_name = "高中"

    # input
    new_students = None
    human_resource = None
    
    # output
    graduated_students = PersonCollection()
    promotion_channel = []

    def __init__(self, society, category, name):
        super().__init__(name, society, category)
        self._init_grade_class(2, 1)


    def _chunk_list(self, lst, size=3):
        """将列表 lst 按 size 一组分块"""
        return [lst[i:i + size] for i in range(0, len(lst), size)]

    def _sports_game(self, grade_id): # 运动会
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')
            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            random.shuffle(students)
            groups = self._chunk_list(students, 4)
            for g in groups:
                t = []
                if teachers:
                    t = [teachers[0]]
                    teachers.pop(0)
                story_event = StoryEvent(
                    event='participate_sports_day',
                    positioned_actors=[g[0]],
                    candidate_actors= g[1:] + t,
                    msg="参加学校运动会"
                )
                self.society.append_story_event(story_event)

    def _final_exam(self):
        grade_id = self.grade_num
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')
            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            random.shuffle(students)
            groups = self._chunk_list(students, 3)
            for g in groups:
                t = []
                if teachers:
                    t = [teachers[0]]
                    teachers.pop(0)
                story_event = StoryEvent(
                    event='final_exam',
                    positioned_actors=[g[0]],
                    candidate_actors= g[1:] + t,
                    msg="参加升学考试"
                )
                self.society.append_story_event(story_event)

    def make_random_story_event(self):
        self._final_exam() # grade 6
        self._sports_game(1) # grade 3

    def update_1y(self):
        self._update_1y(HighSchool)


@OrganizationFactory.register('/edu_research/school/university')
class University(School):

    category_name = "大学"

    # input
    new_students = None
    human_resource = None

    # output
    graduated_students = PersonCollection()
    promotion_channel = []

    def __init__(self, society, category, name):
        super().__init__(name, society, category)
        self._init_grade_class(2, 1)


    def _chunk_list(self, lst, size=3):
        """将列表 lst 按 size 一组分块"""
        return [lst[i:i + size] for i in range(0, len(lst), size)]

    def _sports_game(self, grade_id): # 运动会
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')
            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            random.shuffle(students)
            groups = self._chunk_list(students, 4)
            for g in groups:
                t = []
                if teachers:
                    t = [teachers[0]]
                    teachers.pop(0)
                story_event = StoryEvent(
                    event='sports_game',
                    positioned_actors=[g[0]],
                    candidate_actors= g[1:] + t,
                    msg="参加学校运动会"
                )
                self.society.append_story_event(story_event)

    def _final_exam(self):
        grade_id = self.grade_num
        for i in range(1, self.class_num + 1):
            teachers = self.get_persons_at_position(grade_id, i, 'teacher')
            students = self.get_persons_at_position(grade_id, i, 'student')
            teachers = [inst.person for inst in teachers.values()]
            students = [inst.person for inst in students.values()]
            random.shuffle(students)
            groups = self._chunk_list(students, 3)
            for g in groups:
                t = []
                if teachers:
                    t = [teachers[0]]
                    teachers.pop(0)
                story_event = StoryEvent(
                    event='final_exam',
                    positioned_actors=[g[0]],
                    candidate_actors= g[1:] + t,
                    msg="参加升学考试"
                )
                self.society.append_story_event(story_event)


    def make_random_story_event(self):
        self._final_exam() # grade 6
        self._sports_game(1) # grade 3

    def update_1y(self):
        self._update_1y(University)

class Market:
    def __init__(self):
        pass

class HumanResoucePool:
    def __init__(self):
        self.idle_persons = []

    def add_person(self, person):
        self.idle_persons.append(person)

# /family/spousal 法定配偶
# /family/parental 亲子关系
# /social/partner 非正式伴侣

# @OrganizationFactory.register
# class FamilySpousal:
#     def __init__(self, society, m, f):
#         self.category = '/family/spousal'
#         self.male_status = society.get_status('/family/spousal/male')
#         self.female_status = society.get_status('/family/spousal/female')
#         self.group = {
#             'spousal' : Organization.Group('spousal', 'spousal', self)
#         }
#         male_position = Organization.Position('male', self.male_status, self.spousal_group, 1)
#         female_position = Organization.Position('female', self.female_status, self.spousal_group, 1)
#         male_position.add_person(m)
#         female_position.add_person(f)
#         self.group.position = {
#             'male': male_position,
#             'female': female_position
#         }
#         self.society = society
#         self.name = f'{m}-{f}'
#         # self.add_spousal(m, f)
#         self.state = 'Normal'

#     # def _add_group(self, g):
#     #     self.group[g.name] = g

#     def add_spousal(self, m, f):
#         self.group.position['male'].add_person(m),
#         self.group.position['female'].add_person(f)
#         # self.society.spouse_family[self.name] = self

#     def breakup(self):
#         self.male_position.clear()
#         self.female_position.clear()
#         del self.society.spouse_family[self.name] 

# @OrganizationFactory.register
# class FamilyParental:
#     def __init__(self, society):
#         self.category = '/family/parental'
#         self.father_status = society.get_status('/family/parental/father')
#         self.mother_status = society.get_status('/family/parental/mother')
#         self.child_status = society.get_status('/family/parental/child')
#         self.parental_group = Organization.Group('parental', 'parental', self)
#         self.father_position = Organization.Position(self.father_status, self.parental_group, 1)
#         self.mother_position = Organization.Position(self.mother_status, self.parental_group, 1)
#         self.child_position = Organization.Position(self.child_status, self.parental_group, 1)


# @OrganizationFactory.register
# class SocialPartner:
#     def __init__(self, society, m, f):

#         self.category = '/social/partner'
#         self.boy_status = society.get_status('/social/partner/boy')
#         self.girl_status = society.get_status('/social/parnter/girl')
#         self.group = {}
#         g = Organization.Group('partner', 'partner', self)
#         boy_position = Organization.Position(self.boy_status, self.partner_group, 1)
#         girl_position = Organization.Position(self.girl_status, self.partner_group, 1)
#         boy_position.add_person(m)
#         girl_position.add_person(f)
#         g.positions = {
#             'boy' : boy_position,
#             'girl' : girl_position
#         }
#         self._add_group(g)
#         self.society = society
#         self.name = f'{m}-{f}'
#         self.add_partner(m, f)

#     def _add_group(self, g):
#         self.group[g.name] = g

#     def add_partner(self, m, f):
#         self.male_position.add_person(m)
#         self.female_position.add_person(f)
#         # self.society.spouse_family[self.name] = self

#     def breakup(self):
#         self.male_position.clear()
#         self.female_position.clear()
#         del self.society.spouse_family[self.name] 


class SocietySimulator:
    def __init__(self, world_clock):
        self.world_clock = world_clock
        self.persons: Dict[str, Character] = {}
        self.organizations = {} # category: name: org
        self.spouse_family = {}
        self.parental_family = {}
        self.social_partner = {}

        self.position_map = {}

        self.status_index = StatusMap()
        # self.status_index.build_from_yaml()

        # human resource
        self.new_students = PersonCollection()
        self.human_resource = PersonCollection()

        self.history_snapshot = [] # Year : State;
        # 内容包含： instance : {organziation/group/pos, person.name}, organization: {},

        self.story_events = []

    def match_social_status(self, query, key):
        return self.status_index.match_status(query, key)

    def append_story_event(self, story_event):
        self.story_events.append(story_event)

    def end_turn(self):
        self.story_events = []
        died_person = []
        for c in self.persons.values():
            c.runtime.end_turn()
            if c.runtime.is_end:
                died_person.append(c)
        released_soul = []
        for c in died_person:
            released_soul.append(c.soul)
            del self.persons[c.name]
        return released_soul

    def this_year(self):
        return self.world_clock.year

    def get_status(self, path: str) -> SocialStatus:
        res = self.status_index.get(path)
        if res is None:
            raise ValueError(f"There is no status {path}")
        return res

    def add_person(self, person: Character):
        CharacterRuntime.bind(person, self)
        self.persons[person.name] = person

    def add_characters(self, characters):
        for c in characters:
            CharacterRuntime.bind(c, self)
            self.persons[c.name] = c

    def add_organization(self, category, *args, **kwargs):
        org = OrganizationFactory.create(category, self, *args, **kwargs)
        self.organizations.setdefault(category, {})[org.name] = org

    def get_superior_status(self, status):
        return self.status_index.get_superior_status(status)
    
    def add_spouse_family(self, male, female):
        pass

    def characters_update_1y(self):
        for c in self.persons.values():
            c.runtime.update_1y()
            if c.age == 4:
                self.new_students.add(c)
            # logger.info(f"{c.name} age is {c.age}; new_students_number: {len(self.new_students)}; primary school new students number: {len(PrimarySchool.new_students)}")
            # logger.info(f"{id(PrimarySchool.new_students)} -- {id(self.new_students)}")

    def organization_update_1y(self):
        for orgs in self.organizations.values():
            for org in orgs.values():
                org.update_1y()

    def make_organization_event(self):
        for orgs in self.organizations.values():
            for org in orgs.values():
                org.make_random_story_event()

    def serialize(self):
        data = {
            'organizations' : {
                org_name : org.serialize() for org_name, org in self.organizations.items()
            },
            'persons' : {
                person_name : person.runtime.serialize() for person_name, person in self.persons.items()
            }
        }
        return data
    
    def assign_characters_life_topic(self):
        for c_name, c in self.persons.items():
            c.runtime.assign_life_topic()

    def archive_state(self):
        org_list = []
        for org_cat, org_dict in self.organizations.items():
            for org_name, org in org_dict.items():
                org_list.append(org)
        organizations = {
            org.name : org.serialize() for org in org_list
        }

        # import pdb
        # pdb.set_trace()


        instances = {}
        for org_cat, org_dict in self.organizations.items():
            for org_name, org in org_dict.items():
                instance_list = org.get_all_instances()
                for inst in instance_list:
                    instances[inst.id] = inst.serialize()

        self.history_snapshot.append({
            'year' : self.this_year(),
            'organizations' : organizations,
            'instances' : instances
        })

        for c in self.persons.values():
            c.runtime.archive_state()

    def last_snapshot(self):
        return self.history_snapshot[-1]
    
    def check_relation(self, c1, c2, relations, rule='Any'):
        require_relations = []
        exist_relations = []
        org_set = set()
        for r in relations:
            org_type, relation = r.split(':')
            org_set.add(org_type)
            require_relations.append(relation)
        for org_type in org_set:
            logger.info(f"check relation of {org_type}")
            if org_type == 'school':
                exist_relations.extend(School.get_relation(c1, c2))
                logger.info(f"relations of school is {exist_relations}")

        match_num = 0
        for r in require_relations:
            if r in exist_relations:
                match_num += 1

        if rule == 'ANY':
            return match_num > 0
        elif rule == 'NOT':
            return match_num == 0
        elif rule == 'ALL':
            return match_num == len(require_relations)
        else:
            raise ValueError(f"Unknown match rule {rule}")
        return False

def build_society(world_clock):
    society = SocietySimulator(world_clock)
    society.add_organization('/edu_research/school/primary', '第一小学')
    # society.add_organization('/edu_research/school/primary', '第二小学')
    # society.add_organization('/edu_research/school/primary', '第三小学')
    society.add_organization('/edu_research/school/middle', '第一中学')
    # society.add_organization('/edu_research/school/middle', '第二中学')
    # society.add_organization('/edu_research/school/high', '第一高中')
    # # society.add_organization('/edu_research/school/high', '第一大学')
    # society.add_organization('/edu_research/school/university', '第一大学')

    PrimarySchool.new_students = society.new_students
    PrimarySchool.human_resource = society.human_resource
    # PrimarySchool.graduated_students = society.human_resource

    MiddleSchool.new_students = PrimarySchool.graduated_students
    MiddleSchool.human_resource = society.human_resource
    MiddleSchool.graduated_students = society.human_resource

    # HighSchool.new_students = MiddleSchool.graduated_students
    # HighSchool.human_resource = society.human_resource

    # University.new_students = HighSchool.graduated_students
    # University.human_resource = society.human_resource
    # University.graduated_students = society.human_resource

    return society


if __name__ == '__main__':

    society = build_society()

    for i in range(20):
        name = chr(ord('A') + i)
        society.add_person(f'小{name}')

    for i in range(100):

        story_on_position = {}

        # 跨组织事件 （目前还没有, 有也先通过 hard code 来解决）
        # 临时组织事件 (hard code)

        # 跨部门位置变迁特殊处理
        # 不同机构分开处理，放弃统一处理的追求；
        # 先处理school，其中的位置变迁；
        # 先生成故事，再转移状态

        for p in society.persons.values():
            p.update_1y()

        # 先 update，再 生成随机故事
        # step-2 更新状态
        # 升学、升级
        for name, org in orgs.items():
            org.update_1y()

        # step-3 加入新人
        # for p in society.persons.values():
        #     society.assign_status(p)

        # 根据person状态把person加到对应的资源池中

        # 跨学校之间的活动

        # 考试、运动会、秋游、教学活动 等各种学校的事情
        cat = '/edu_research/school/'
        orgs = society.organizations[cat]

        # step-1 生成事件 （和机构相关的事件）
        for name, org in orgs.items():
            org.make_random_storyevent()

        # 和家庭相关的

        # 随机的一般社交事件
