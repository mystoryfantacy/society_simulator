# models.py
from typing import List, Dict, Any, Tuple, Optional
from pydantic import BaseModel, Field

class RoleRequirement(BaseModel):
    name: str
    require: bool
    age_range: Optional[Tuple[int, int]] = None
    age_in: Optional[List[int]] = None
    state: Optional[List[str]] = None
    status: Optional[List[str]] = None


class Effect(BaseModel):
    type: str
    value: Any

class RelationConstraint(BaseModel):
    type: str
    roles: List[str]
    is_not: Optional[List[str]] = None
    is_is: Optional[List[str]] = Field(None, alias='is') # 'is' is a keyword

class Constraint(BaseModel):
    type: str
    value: Any

class Prompt(BaseModel):
    requirements: List[str]
    template: str

class Storylet(BaseModel):
    id: str
    title: str
    description: str = ""
    category: str = "Memorable"
    topic: str = ""
    trigger_event: List[str] = []
    key_word: List[str] = []
    key_state: List[str] = []
    key_event: List[str] = []
    roles: List[RoleRequirement]
    effects: List[Effect] = []
    constraints: List[Constraint] = []
    options: Dict[str, Any] = {}
    essential: bool = False
    short_story: str = ""
    prompt: Prompt

class CharacterRelation(BaseModel):
    target_id: str
    relation_type: str

class CharacterState(BaseModel):
    current: str
    prev: str
    event: List[str] # List of event IDs

class CharacterHistory(BaseModel):
    age: int
    event: List[str] # List of event IDs
    role: List[Dict]
    state: Dict[str, str] = {}

class Character(BaseModel):
    id: str
    soul: Any
    name: str
    gender: str
    age: int
    interests: List[str]
    tags: List[str] = []
    relations: List[CharacterRelation] = []
    history: List[CharacterHistory] = []
    state: Dict[str, str] = {}
    role: List[str] = []
    profession: Optional[str] = None
    runtime: Any = None