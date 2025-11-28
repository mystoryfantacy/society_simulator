from typing import List
from .state_schema import Transition, StateMachineSchema, State
from munch import Munch
import random


class RuntimeContext:
    class Transition:
        def __init__(self, source_state: State, transition: Transition, weight: int):
            self.source_state = source_state
            self.transition = transition
            self.weight = weight

    def __init__(self, schema: StateMachineSchema):
        if schema.root_state._is_instant:
            raise ValueError("root state should be steady !")
        
        # immutable fields
        self.schema = schema

        # mutable fields
        self.current_path = []  # 从 root 到当前激活子状态的路径
        self.vars = {}
        self.is_final = False

        # init context and init state
        self._init_vars_from_schema(schema)
        self.enter(schema.root_state)

    def _init_vars_from_schema(self, schema: StateMachineSchema):
        # 遍历 schema 树，把 context_vars merge 到运行时
        self.vars.update(schema.init_context)
        self.vars = Munch(self.vars)

    def enter(self, state: State):
        """进入状态，并递归进入 initial 子状态"""
        if state.on_entry:
            state.on_entry(self)

        self.current_path.append(state)

        if hasattr(state, "final") and state.final:
            self.is_final = True
            return

        if state.initial:
            child = self._find_child(state, state.initial)
            if not child:
                raise ValueError(f"Initial state {state.initial} not found in {state.name}")
            self.enter(child)
        else:
            child = state.children[0] if state.children else None
            if child:
                self.enter(child)

    def leave(self, state: State):
        """退出状态（递归退出子状态）"""
        # 如果当前状态有子状态，先退出最深的子状态
        if state.children and self.current_path and self.current_path[-1] in state.children:
            child = self.current_path[-1]
            self.leave(child)
        # 执行自身 on_leave
        if state.on_leave:
            state.on_leave(self)
        self.current_path.pop()

    def handle(self, transition: 'RuntimeContext.Transition'):
        """处理事件：从最深子状态往上找可用 transition"""
        if self.is_final:
            return False

        state = transition.source_state
        t = transition.transition
        if t.event.startswith('null@'):
            return True
        self._do_transition(state, t)
        return True

        raise ValueError(f"No transition {transition.transition} found for state {self.current_state.path}")
    
    def react_to_event(self, event):
        for state in reversed(self.current_path):
            for t in state._passive_transitions:
                if t.event == event and (t.guard is None or t.guard(self, t.event)):
                    self._do_transition(state, t)
                    return True
        return False
    
    def get_passive_transitions(self):
        transitions = []
        for state in reversed(self.current_path):
            transitions.extend(state._passive_transitions)
        return transitions

    def reach_next_state(self, target):
        backup_path = self.current_path.copy()
        backup_vars = self.vars.copy()
        backup_is_final = self.is_final

        instant_state = []
        for state in reversed(self.current_path):
            for t in state.transitions:
                target_ = self.schema._resolve_target(state, t.target)
                init_state = [target_] + target_.get_init_child() if target_ else []
                if target in init_state:
                    if t.guard is None or t.guard(self, t.event):
                        # print(f"transition on {t.event} from {state.path} to {t.target}")
                        self._do_transition(state, t)
                        return target.name, state.name, [t.event]
                    
                if t.guard is None or t.guard(self, t.event):
                    for target_ in init_state:
                        if target_._is_instant:
                            instant_state.append((state, t))

        for s,t in instant_state:
            self._do_transition(s, t)
            target_, current, event_list = self.reach_next_state(target)
            if target_:
                return target_, s.name, [t.event] + event_list
            else:
                self.current_path = backup_path.copy()
                self.vars = backup_vars.copy()
                self.is_final = backup_is_final

        return None, None, []
    
    def reachable_state(self, target):
        if isinstance(target, str):
            target = self.schema.get_target(target)
            if not target:
                raise ValueError(f"Target state {target} not found")

        backup_path = self.current_path.copy()
        backup_vars = self.vars.copy()
        backup_is_final = self.is_final

        target, current, event_list = self.reach_next_state(target)

        self.current_path = backup_path.copy()
        self.vars = backup_vars.copy()
        self.is_final = backup_is_final

        return target, current, event_list
    
    def go_to_steady_state(self):
        steady = False
        src = None
        target = None
        event_list = []
        while not steady:
            steady = True
            for state in reversed(self.current_path):
                if state._is_instant:
                    src = state if src is None else src
                    next_states = self._get_next_states(state)
                    t =  self._get_random_transition(next_states)
                    if t is None:
                        raise ValueError(f"No transition found for instant state {src.path}")
                    event_list.append(t.transition.event)
                    self.handle(t)
                    target = self.current_state
                    steady = False
                    break
                
        return target.name, src.name, event_list

    def tick_1y(self):
        if self.is_final:
            return None, None, []

        event_list = []
        t = self.get_random_transition()
        prev_state = self.current_state.path
        if t is None:
            raise ValueError(f"No transition found for state {prev_state}")
        elif t.transition.event.endswith('@0'):
            raise ValueError(f"Instant state is not expected at the begin of the year. state={prev_state}, event={event}")
        else:
            self.handle(t)
            event_list.append(t.transition.event)

        # handle instant state immediately
        while True:
            t = self.get_random_transition()
            if t is not None and t.transition.event.endswith('@0'):
                self.handle(t)
                event_list.append(t.transition.event)
                continue
            else:
                break

        current_state = self.current_state.path

        return current_state, prev_state, event_list

    def _find_lca(self, s1: State, s2: State):
        path1 = self._path_to_root(s1)
        path2 = self._path_to_root(s2)
        lca = None
        for a, b in zip(reversed(path1), reversed(path2)):
            if a is b:
                lca = a
            else:
                break
        return lca

    def _path_to_root(self, state):
        path = []
        while state:
            path.append(state)
            state = state.parent
        return path

    def _do_transition(self, source_state: State, transition: 'Transition'):
        target = self.schema._resolve_target(source_state, transition.target)
        if not target:
            raise ValueError(f"Target state {transition.target} not found")

        lca = self._find_lca(source_state, target)

        # 退出到 LCA
        while self.current_path and self.current_path[-1] != lca:
            self.leave(self.current_path[-1])

        # 从 LCA 下钻到 target
        enter_path = []
        state = target
        while state and state != lca:
            enter_path.append(state)
            state = state.parent
        for s in reversed(enter_path[1:]):
            if s.on_entry:
                s.on_entry(self)
        self.enter(target)

    def _find_child(self, state: State, name: str):
        for c in state.children:
            if c.name == name:
                return c
        return None

    def _find_state(self, state: State, name: str):
        if state.name == name:
            return state
        for c in state.children:
            found = self._find_state(c, name)
            if found:
                return found
        return None

    @property
    def current_state(self):
        return self.current_path[-1] if self.current_path else None
    
    def _get_random_transition(self, next_states: List['RuntimeContext.Transition']):
        # next_states = self.get_next_states()
        if not next_states:
            return None
        
        probabilities = [item.weight for item in next_states]
        total_probability = sum(probabilities)
        if total_probability == 0:
            return None
        
        # Normalize probabilities if they don't sum to 1
        normalized_probabilities = [p / total_probability for p in probabilities]
        
        # Sample an item based on normalized probabilities
        chosen_index = random.choices(range(len(next_states)), weights=normalized_probabilities, k=1)[0]
        
        return next_states[chosen_index]
    
    def get_random_transition(self):
        next_states = self.get_all_transitions()
        return self._get_random_transition(next_states)

    def _get_all_transitions(self, state):
        if self.is_final:
            return []
        
        next_states = []

        for t,w in state.transition_probability(self):
            if t.guard is None or t.guard(self, t.event):
                # print(f"transition on {event} from {state.path} to {t.target}")
                # print(t,w)
                next_states.append(RuntimeContext.Transition(state, t, w))

        return next_states
    
    def get_all_transitions(self):
        next_states = []

        for state in reversed(self.current_path):
            next_states.extend(self._get_all_transitions(state))

        return next_states
    


