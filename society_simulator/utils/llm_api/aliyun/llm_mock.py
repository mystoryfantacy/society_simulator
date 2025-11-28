import os
import hashlib
from sentence_transformers import SentenceTransformer
import numpy as np

class LLMClient:
    def __init__(self, llm_mock_data_path):
        self.model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

        # 预处理目录下所有文件的向量
        file_paths, vectors, res = self.preprocess_directory_vectors(llm_mock_data_path)
        self.file_paths = file_paths
        self.vectors = vectors
        self.response = res

    def calculate_directory_md5(self, directory_path):
        md5_dict = {}
        for root, dirs, files in os.walk(directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'rb') as f:
                        md5_hash = hashlib.md5()
                        for chunk in iter(lambda: f.read(4096), b""):
                            md5_hash.update(chunk)
                        md5_dict[file_path] = md5_hash.hexdigest()
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")
        return md5_dict

    def call(self, require, content, model=None):
        assert require == ''
        _, _, res = self.find_most_similar_file(content)
        return res

    def calculate_text_similarity(self, file_path1, file_path2):
        """计算两个文本文件的相似性
        Args:
            file_path1: 第一个文本文件路径
            file_path2: 第二个文本文件路径
        Returns:
            float: 两个文本的余弦相似度，范围在[-1, 1]之间
        """
        try:
            with open(file_path1, 'r', encoding='utf-8') as f1, \
                 open(file_path2, 'r', encoding='utf-8') as f2:
                text1 = f1.read()
                text2 = f2.read()
                
                # 使用SentenceTransformer将文本转换为向量
                embedding1 = self.model.encode(text1)
                embedding2 = self.model.encode(text2)

                # 计算余弦相似度
                similarity = np.dot(embedding1, embedding2) / \
                            (np.linalg.norm(embedding1) * np.linalg.norm(embedding2))
                return similarity
        except Exception as e:
            print(f"Error calculating similarity: {e}")
            return None

    def preprocess_directory_vectors(self, directory_path):
        """预处理目录下所有文件的向量表示
        Args:
            directory_path: 要处理的目录路径
        Returns:
            tuple: (文件路径列表, 向量矩阵)
        """
        file_paths = []
        texts = []
        
        for root, dirs, files in os.walk(directory_path):
            for file in files:
                if not file.endswith('_prompt.md'):
                    continue  # 只处理 prompt
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        text = f.read()
                        file_paths.append(file_path)
                        texts.append(text)
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")
                    continue
        
        if not texts:
            raise ValueError(f"No text files found in the directory {directory_path}.")

        # 批量计算所有文本的向量表示
        vectors = self.model.encode(texts)

        res_files = [f.replace('_prompt.md', '_response.txt') for f in file_paths]
        res = []
        for file_path in res_files:
            if os.path.exists(file_path):
                res.append(open(file_path, 'r', encoding='utf-8').read())
            else:
                res.append('')

        return file_paths, vectors, res

    def find_most_similar_file(self, target_text):
        """找出与目标文件最相似的文件
        Args:
            target_text: 目标内容
        Returns:
            tuple: (最相似文件路径, 相似度值)
        """

        if not self.file_paths:
            return None, -1, None

        try:            
            # 计算目标文件的向量表示
            target_vector = self.model.encode(target_text)

            # 计算目标向量与所有文件向量的余弦相似度
            similarities = np.dot(self.vectors, target_vector) / \
                          (np.linalg.norm(self.vectors, axis=1) * np.linalg.norm(target_vector))
            
            # 使用np.argmax找出最相似的文件
            max_idx = np.argmax(similarities)
            most_similar_file = self.file_paths[max_idx] if max_idx >= 0 else None
            max_similarity = similarities[max_idx] if max_idx >= 0 else -1
            target_response = self.response[max_idx] if max_idx >= 0 else None
            
            return most_similar_file, max_similarity, target_response
            
        except Exception as e:
            print(f"Error finding similar file: {e}")
            return None, -1, ""