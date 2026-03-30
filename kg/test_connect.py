import re
import json
from py2neo import Graph
from collections import defaultdict
from dotenv import load_dotenv
import os 

'''
测试连接
'''
load_dotenv()

NEO4J_URL = os.getenv("NEO4J_URL")
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")



#连接图数据库
graph = Graph(NEO4J_URL,auth=(NEO4J_USER,NEO4J_PASSWORD))

# 测试连接
try:
    graph.run("RETURN 1")
    print("成功连接到 Neo4j 数据库")
except Exception as e:
    print(f"连接 Neo4j 数据库失败: {e}")

# 1) 测试：获取 Neo4j 版本
print(graph.run("RETURN 1 AS ok").data())
print(graph.run("CALL dbms.components() YIELD name, versions RETURN name, versions").data())

# 2) 测试：Movie graph 里查 5 部电影
print(graph.run("MATCH (m:Movie) RETURN m.title AS title LIMIT 5").data())