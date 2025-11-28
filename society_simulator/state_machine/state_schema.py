from typing import Callable, Dict, Optional, Any, List

from contextlib import contextmanager
import threading

# --- Data model ---
class Transition:
    def __init__(self, event, target=None, guard=None, emit=[], trigger='auto'):
        self.target = target
        self.event = event
        self.guard = guard
        self.emit = emit
        self.trigger = trigger

    def __repr__(self):
        return f"<Transition event={self.event} → {self.target}, guard={self.guard}>"
    
# special_event_prefix = ['tick_1y', 'tick_0', ]

def default_transition_probability(ctx):
    n = len(ctx.current_state.transitions)
    prob = [ (t, 1 / n) for t in ctx.current_state.transitions]
    return prob


# 区分 terminal state；non-terminal state
# 只有 terminal state 可以有 transition
#
class State:
    _state_stack = threading.local()

    def __init__(self, name, is_init=False, parent=None):
        self.name = name
        self.on_entry: Optional[Callable] = None
        self.on_leave: Optional[Callable] = None
        self.get_random_event: Optional[Callable] = None
        self.transition_probability = default_transition_probability
        self.transitions = []
        self._passive_transitions = []
        self.children = []
        self.initial = None
        self.parent = parent
        self.path = f"{parent.path}/{name}" if parent else name
        self._is_init = is_init
        self._is_instant = False

        self.context_vars = {}  # <--- 声明上下文变量

    # 声明上下文变量方法
    def declare_context(self, **kwargs):
        """
        例如:
        state.declare_context(counter=0, user=None)
        """
        self.context_vars.update(kwargs)

    def __enter__(self):
        if not hasattr(State._state_stack, "stack"):
            State._state_stack.stack = []

        if State._state_stack.stack:
            parent = State._state_stack.stack[-1]
            self.parent = parent
            self.path = f"{parent.path}/{self.name}"
            parent.children.append(self)
            # 如果这个子状态标记了 is_init=True，则设置父状态的初始子状态
            if self._is_init:
                if parent.initial is not None:
                    raise ValueError(f"Parent state {parent.name} already has an initial state: {parent.initial}")
                parent.initial = self.name

        State._state_stack.stack.append(self)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        State._state_stack.stack.pop()

    def transition(self, event, target, guard=None, emit=[]):
        if not self.transitions:
            if event.endswith('@0'):
                self._is_instant = True
        else:
            if self._is_instant and not event.endswith('@0'):
                raise ValueError("A instant state should have tick_0 event only!")
            if not self._is_instant and event.endswith('@0'):
                raise ValueError("A steady state should not have tick_0 event!")

        self.transitions.append(Transition(event, target, guard, emit))
        return self
    
    def passive_transition(self, event, target, guard=None, emit=[]):
        assert '@' not in event
        self._passive_transitions.append(Transition(event, target, guard, emit))
        return self

    def on(self, event, target, guard=None, emit=[], active=True):
        return self.transition(event, target, guard, emit) \
            if active else self.passive_transition(event, target, guard, emit)
    
    def _get_init_child(self):
        for c in self.children:
            if c._is_init:
                init_state = c._get_init_child()
                return [c] + init_state if init_state else [c]
        
        if self.children:
            s = self.children[0]
            init_state = s._get_init_child()
            return [s] + init_state if init_state else [s]
        
        return []

    def get_init_child(self):
        return self._get_init_child()

    def build_index(self, index_by_path, index_by_name):
        index_by_path[self.path] = self
        index_by_name.setdefault(self.name, []).append(self)
        for c in self.children:
            c.build_index(index_by_path, index_by_name)

    def freeze(self):
        """在 schema 定义完成后冻结，构建索引"""
        if self.transition_probability != default_transition_probability:
            if self.transitions:
                raise ValueError("only one of transitions and transition_probability should be set!")
            # self.transitions = [ t[0] for t in self.transition_probability(None) ]

        for c in self.children:
            c.freeze()


    @classmethod
    def set_method(cls, state):
        """
        装饰器：根据函数名自动赋值给 state 对应属性
        支持 on_entry / on_leave / action 等
        """
        def decorator(func):
            name = func.__name__
            if not hasattr(state, name):
                raise AttributeError(f"State has no attribute '{name}'")
            setattr(state, name, func)
            return func
        return decorator

class RootState(State):
    def __init__(self, schema: 'StateMachineSchema', name=None):
        if name is None:
            name = schema.name
        super().__init__(name, is_init=True)
        schema.set_root(self)
        self.schema = schema

    def __enter__(self):
        return super().__enter__()

    def __exit__(self, exc_type, exc_val, exc_tb):
        res = super().__exit__(exc_type, exc_val, exc_tb)
        self.schema.freeze()
        return res

class StateMachineSchema:
    def __init__(self, name, init_context: Optional[Dict[str, Any]] = None):
        self.name = name
        self.root_state: State = None
        self.init_context = init_context or {}

        self._index_by_path = {}
        self._index_by_name = {}

    def set_root(self, state: State):
        self.root_state = state

    def freeze(self):
        """在 schema 定义完成后冻结，构建索引"""
        self.root_state.freeze()

        self._index_by_path = {}
        self._index_by_name = {}

        self.root_state.build_index(self._index_by_path, self._index_by_name)

        return self
    
    def _resolve_target(self, source_state: State, target_name: str):
        # 1. 如果 target 是绝对路径
        if not target_name:
            import pdb
            pdb.set_trace()
        if "/" in target_name:
            return self._index_by_path.get(target_name, None)

        # 2. 从当前状态向上查找子节点
        state = source_state
        while state:
            for c in state.children:
                if c.name == target_name:
                    return c
            state = state.parent

        # 3. 全局唯一名字
        candidates = self._index_by_name.get(target_name, [])
        if len(candidates) == 1:
            return candidates[0]
        elif len(candidates) > 1:
            raise ValueError(f"Ambiguous state name '{target_name}', use full path instead")
        return None
    
    def get_target(self, target_name):
        # 1. 如果 target 是绝对路径
        if "/" in target_name:
            return self._index_by_path.get(target_name, None)

        # 3. 全局唯一名字
        candidates = self._index_by_name.get(target_name, [])
        if len(candidates) == 1:
            return candidates[0]
        elif len(candidates) > 1:
            raise ValueError(f"Ambiguous state name '{target_name}', use full path instead")
        return None        


def visualize(state, indent=0):
    prefix = " " * indent
    init_mark = f" [init→ {state.initial}]" if state.initial else ""
    print(f"{prefix}{state.name}{init_mark}")
    for t in state.transitions:
        g = " [guard]" if t.guard else ""
        print(f"{prefix}  ({t.event}) → {t.target}{g}")
    for child in state.children:
        visualize(child, indent + 2)


