
from mongoengine import connect, disconnect

# 连接MongoDB
MONGO_DATABASE_NAME = 'adv_world_server' # server MongoDB数据库名称
# MONGO_DATABASE_NAME = 'test_mongo_db' # tmp test MongoDB数据库名称
MONGO_HOST = 'localhost' # 你的MongoDB主机地址
MONGO_PORT = 27017 # 你的MongoDB端口

def connect_mongodb():
    connect(
        MONGO_DATABASE_NAME,
        host=MONGO_HOST,
        port=MONGO_PORT,
        uuidRepresentation='standard',
        connect=False)
    print("connect to mock mongodb...")