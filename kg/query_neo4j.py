"""
查询Neo4j中的DBD知识图谱数据
"""

import sys
import io
from py2neo import Graph
from dotenv import load_dotenv
import os

# 设置标准输出编码为UTF-8
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


class Neo4jQuery:
    def __init__(self):
        """初始化Neo4j连接"""
        load_dotenv()

        NEO4J_URL = os.getenv("NEO4J_URL")
        NEO4J_USER = os.getenv("NEO4J_USER")
        NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

        self.graph = Graph(NEO4J_URL, auth=(NEO4J_USER, NEO4J_PASSWORD))

    def query_killer_info(self, killer_name):
        """查询杀手详细信息"""
        print(f"\n{'='*60}")
        print(f"查询杀手: {killer_name}")
        print(f"{'='*60}")

        # 查询杀手基本信息
        query = f"""
        MATCH (k:杀手 {{name: '{killer_name}'}})
        RETURN k
        """
        result = self.graph.run(query).data()

        if result:
            killer = result[0]['k']
            print("\n基本信息:")
            for key, value in killer.items():
                print(f"  {key}: {value}")

        # 查询杀手的技能
        query = f"""
        MATCH (k:杀手 {{name: '{killer_name}'}})-[r:拥有技能]->(s)
        RETURN s.name AS skill
        """
        skills = self.graph.run(query).data()
        if skills:
            print("\n专属技能:")
            for skill in skills:
                print(f"  - {skill['skill']}")

        # 查询杀手的武器和力量
        query = f"""
        MATCH (k:杀手 {{name: '{killer_name}'}})-[r:使用武器|使用力量]->(w)
        RETURN type(r) AS rel_type, w.name AS name
        """
        equipment = self.graph.run(query).data()
        if equipment:
            print("\n装备:")
            for eq in equipment:
                print(f"  {eq['rel_type']}: {eq['name']}")

    def query_survivor_info(self, survivor_name):
        """查询幸存者详细信息"""
        print(f"\n{'='*60}")
        print(f"查询幸存者: {survivor_name}")
        print(f"{'='*60}")

        # 查询幸存者基本信息
        query = f"""
        MATCH (s:幸存者 {{name: '{survivor_name}'}})
        RETURN s
        """
        result = self.graph.run(query).data()

        if result:
            survivor = result[0]['s']
            print("\n基本信息:")
            for key, value in survivor.items():
                print(f"  {key}: {value}")

        # 查询幸存者的技能
        query = f"""
        MATCH (s:幸存者 {{name: '{survivor_name}'}})-[r:拥有技能]->(sk)
        RETURN sk.name AS skill
        """
        skills = self.graph.run(query).data()
        if skills:
            print("\n专属技能:")
            for skill in skills:
                print(f"  - {skill['skill']}")

    def query_skill_info(self, skill_name):
        """查询技能详细信息"""
        print(f"\n{'='*60}")
        print(f"查询技能: {skill_name}")
        print(f"{'='*60}")

        # 查询技能归属角色
        query = f"""
        MATCH (s {{name: '{skill_name}'}})-[r:归属角色]->(c)
        RETURN c.name AS character, labels(c)[0] AS type
        """
        result = self.graph.run(query).data()

        if result:
            char = result[0]
            print(f"\n归属角色: {char['character']} ({char['type']})")

        # 查询技能属性
        query = f"""
        MATCH (s {{name: '{skill_name}'}})
        RETURN s
        """
        result = self.graph.run(query).data()
        if result:
            skill = result[0]['s']
            print("\n技能属性:")
            for key, value in skill.items():
                if key != 'name':
                    print(f"  {key}: {value}")

    def query_game_mechanic(self, mechanic_name):
        """查询游戏机制信息"""
        print(f"\n{'='*60}")
        print(f"查询游戏机制: {mechanic_name}")
        print(f"{'='*60}")

        # 查询机制属性
        query = f"""
        MATCH (m:游戏机制 {{name: '{mechanic_name}'}})
        RETURN m
        """
        result = self.graph.run(query).data()

        if result:
            mechanic = result[0]['m']
            print("\n机制属性:")
            for key, value in mechanic.items():
                print(f"  {key}: {value}")

        # 查询相关关系
        query = f"""
        MATCH (m:游戏机制 {{name: '{mechanic_name}'}})-[r]-(other)
        RETURN type(r) AS relation, other.name AS entity, labels(other)[0] AS type
        """
        relations = self.graph.run(query).data()
        if relations:
            print("\n相关关系:")
            for rel in relations:
                print(f"  {rel['relation']}: {rel['entity']} ({rel['type']})")

    def list_all_killers(self):
        """列出所有杀手"""
        print(f"\n{'='*60}")
        print("所有杀手列表")
        print(f"{'='*60}\n")

        query = """
        MATCH (k:杀手)
        RETURN k.name AS name, k.难度等级 AS difficulty
        ORDER BY k.name
        """
        result = self.graph.run(query).data()

        for i, killer in enumerate(result, 1):
            difficulty = killer.get('difficulty', '未知')
            print(f"{i:2}. {killer['name']:<20} (难度: {difficulty})")

    def list_all_survivors(self):
        """列出所有幸存者"""
        print(f"\n{'='*60}")
        print("所有幸存者列表")
        print(f"{'='*60}\n")

        query = """
        MATCH (s:幸存者)
        RETURN s.name AS name, s.难度等级 AS difficulty
        ORDER BY s.name
        """
        result = self.graph.run(query).data()

        for i, survivor in enumerate(result, 1):
            difficulty = survivor.get('difficulty', '未知')
            print(f"{i:2}. {survivor['name']:<20} (难度: {difficulty})")

    def find_skills_by_character_type(self, char_type):
        """根据角色类型查找技能"""
        print(f"\n{'='*60}")
        print(f"{char_type}的所有技能")
        print(f"{'='*60}\n")

        query = f"""
        MATCH (c:{char_type})-[r:拥有技能]->(s)
        RETURN c.name AS character, s.name AS skill
        ORDER BY c.name, s.name
        """
        result = self.graph.run(query).data()

        current_char = None
        for record in result:
            if current_char != record['character']:
                current_char = record['character']
                print(f"\n{current_char}:")
            print(f"  - {record['skill']}")


def main():
    """主函数 - 演示各种查询"""
    querier = Neo4jQuery()

    print("\n" + "="*60)
    print("DBD知识图谱查询演示")
    print("="*60)

    # 查询杀手信息
    querier.query_killer_info("陷阱杀手")

    # 查询幸存者信息
    querier.query_survivor_info("德怀特·费菲尔德")

    # 查询技能信息
    querier.query_skill_info("携手合作")

    # 查询游戏机制
    querier.query_game_mechanic("发电机")

    # 列出所有杀手
    querier.list_all_killers()

    # 列出所有幸存者
    querier.list_all_survivors()

    # 查找杀手技能
    querier.find_skills_by_character_type("杀手")


if __name__ == "__main__":
    main()
