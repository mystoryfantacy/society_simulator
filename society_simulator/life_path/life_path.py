import yaml
from pprint import pprint
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_path(file_name):
    return os.path.join(BASE_DIR, file_name)

def load_yaml_file(file_path: str):
    with open(file_path, 'r', encoding='utf-8') as f:
        # 加载YAML数据
        yaml_data = yaml.safe_load(f)
        # 将数据存入字典
        return yaml_data
    

data = load_yaml_file(get_path('path_02.yaml'))

# pprint(data, width=120)

core_theme = data['topic_conflict']

stages = ['stage_1', 'stage_2', 'stage_3', 'stage_4', 'stage_5', 'stage_6']

years = []
for stage in stages:
    stage = data['life_path'][stage]
    for s in stage['states']:
        for y in s['year_themes']:
            # print(y['emotion_core'])
            years.append({
                'emotion': y['emotion_core'],
                'action': y['action_constraint'],
                'end': y['coda_intent']
            })

life_path = []

def load_life_path(f):
    with open(get_path(f), 'r') as f:
        yaml_data = yaml.safe_load(f)
        for d in yaml_data:
            del d['age']
        life_path.append(yaml_data)

for i in range(5, 11):
    n = f"00{i}"
    f = f'path_{n[-2:]}.yaml'
    load_life_path(f)

