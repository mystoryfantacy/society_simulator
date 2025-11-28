import yaml

yaml_text = """
edu_research:
  - school:
    - STATUS: [teacher, student, teaching-teamleader, principal, vice-principal, academic-director]
    - primary
    - middle
    - high
    - university
social:
  - family:
    - STATUS: [father, mother, child]
"""


# 一个原则： 前缀要一样
# 声明 关系时，只写后半部分，之后解析的时候自动补全前半部分，但要求前半部分都一样。

status_order = """
order:
  teacher: [teaching-teamleader]
  teaching-teamleader: [academic-director]
  academic-director: [vice-principal]
  vice-principal: [principal]
  principal: []
"""

# social_status_track = """
# school/teacher:
#   SuperiorExpert: []
#   SuperiorManager: [shool/teaching-teamleader]
# school/teaching-teamleader:
#   SuperiorExpert: []
#   SuperiorManager: [school/academic]
# """

class SocialStatus:
    """社会地位类型（如 学生、老师、父亲）"""
    def __init__(self, path: str, name: str):
        self.path = path                # 完整路径 /edu_research/school/student
        self.name = name
        self.instances = {}
        self.open_positions = {}

    def full_path(self):
        return f"{self.path}/{self.name}"

    def __repr__(self):
        return f"<SocialStatus {self.path}/{self.name}>"

class StatusMap:
    def __init__(self):
        self.status_map = {} # status_name : status_category_path
        yaml_dict = yaml.safe_load(yaml_text)
        self.build_from_yaml(yaml_dict)
        self.build_status_order(status_order)

        print('status_map:', self.status_map)

    def get(self, status):
        status = status.strip('/')
        category_node = status.split('/')
        status = category_node[-1]
        query = list(reversed(category_node[:-1]))
        matched = []
        if status in self.status_map:
            for s in self.status_map[status]:
                path = list(reversed(s.path.split('/')))
                if self._match_path(query, path):
                    matched.append(s)
        if len(matched) > 1:
            raise ValueError("The given status category is ambiguous and matched more than one.")
        if not matched:
            return None
        return matched[0]

    def match_status(self, query, key):
        try:
            q = query.strip('/').split('/')
            q.reverse()
            k = key.strip('/').split('/')
            k.reverse()
            if not q[0] == k[0]:
                return False
            q.pop(0)
            k.pop(0)
        except Exception as e:
            print(query, 'vs', key)
            raise e
        return self._match_path(q, k)

    def _match_path(self, query, key):
        if not query:
            return False
        query_idx = 0
        for k in key:
            if k == query[query_idx]:
                query_idx += 1
            if query_idx == len(query):
                break
        return query_idx == len(query)
    
    def build_from_yaml(self, yaml_dict):
        for category,sub_category in yaml_dict.items():
            status, sub_category = self._split_items(sub_category)
            for node in sub_category:
                self._parse_sub_category(node, [category], status)

    def _split_items(self, category_list):
        status = []
        path = []
        for n in category_list:
            if isinstance(n, dict) and 'STATUS' in n:
                assert len(n) == 1
                status = n['STATUS'].copy()
            else:
                path.append(n)
                
        return status, path
              
    def _parse_sub_category(self, node, current_path, current_status):
        if isinstance(node, dict):
            assert len(node) == 1
            k = list(node.keys())[0]
            v = list(node.values())[0]
            status, sub_category = self._split_items(v)
            for cat in sub_category:
                self._parse_sub_category(cat, current_path + [k], current_status + status)
        elif isinstance(node, str):
            path = '/'.join(current_path) + '/' + node
            for s in current_status:
                self.status_map.setdefault(s, []).append(SocialStatus(path, s))
        else:
            raise ValueError(f"{type(node)} is not expected to be in status node!")
        
    def build_status_order(self, status_order):
        all_status_path = []
        for status_list in self.status_map.values():
            for s in status_list:
              all_status_path.append(s.full_path())

        status_name_map = {}
        yaml_dict = yaml.safe_load(status_order)
        order_map = yaml_dict['order']
        for k,v in order_map.items():
            status_name_map[k] = []
            for n in v:
                status_name_map[k] = []

        for p in all_status_path:
            for n,v_list in status_name_map.items():
                if p.endswith(n) and len(n) < len(p):
                    v_list.append(p[:-len(n)])

        extend_status_order_map = {}
        for k,v_list in order_map.items():
            for prefix in status_name_map[k]:
                for v in v_list:
                    if prefix in status_name_map[v]:
                        extend_status_order_map.setdefault(f"{prefix}/{k}", []).append(f"{prefix}/{v}")

        self.status_order_map = extend_status_order_map

        tmp_status_set = set()

        for k,v in order_map.items():
            tmp_status_set.add(k)
            for n in v:
                tmp_status_set.add(n)

        self.ordered_status = list(tmp_status_set)

    def get_superior_status(self, status):
        return self.status_order_map.get(status, [])
    
    def get_ordered_status(self):
        return self.ordered_status


        
                    
