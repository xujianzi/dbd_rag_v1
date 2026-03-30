"""
将三元组数据导入Neo4j图数据库
"""

import sys
import io
import json
from pathlib import Path
from py2neo import Graph, Node, Relationship
from dotenv import load_dotenv
import os
from collections import defaultdict

# 设置标准输出编码为UTF-8
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


class Neo4jImporter:
    def __init__(self):
        """初始化Neo4j连接"""
        load_dotenv()

        NEO4J_URL = os.getenv("NEO4J_URL")
        NEO4J_USER = os.getenv("NEO4J_USER")
        NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

        print(f"正在连接到Neo4j数据库: {NEO4J_URL}")
        self.graph = Graph(NEO4J_URL, auth=(NEO4J_USER, NEO4J_PASSWORD))

        # 测试连接
        try:
            self.graph.run("RETURN 1")
            print("✓ 成功连接到Neo4j数据库\n")
        except Exception as e:
            print(f"✗ 连接Neo4j数据库失败: {e}")
            raise

        # 用于缓存已创建的节点
        self.node_cache = {}

    def clear_database(self):
        """清空数据库（谨慎使用）"""
        print("正在清空数据库...")
        self.graph.run("MATCH (n) DETACH DELETE n")
        print("✓ 数据库已清空\n")

    def load_triplets(self):
        """加载三元组数据"""
        kg_dir = Path("kg")

        # 读取实体-关系-实体三元组
        hrt_file = kg_dir / "triplets_head_rel_tail.txt"
        with open(hrt_file, 'r', encoding='utf-8') as f:
            self.hrt_triplets = [line.strip().split(' ', 2) for line in f if line.strip()]

        # 读取实体-属性-值三元组
        eav_file = kg_dir / "triplet_enti_attr_value.txt"
        with open(eav_file, 'r', encoding='utf-8') as f:
            self.eav_triplets = [line.strip().split(' ', 2) for line in f if line.strip()]

        print(f"✓ 加载了 {len(self.hrt_triplets)} 个实体-关系-实体三元组")
        print(f"✓ 加载了 {len(self.eav_triplets)} 个实体-属性-值三元组\n")

    def extract_entity_info(self):
        """提取实体信息（名称和类型）"""
        self.entity_types = {}

        # 从EAV三元组中提取实体类型
        for entity, attr, value in self.eav_triplets:
            if attr == '角色类型':
                self.entity_types[entity] = value
            elif attr == '对象类型' and entity not in self.entity_types:
                self.entity_types[entity] = value

        # 从HRT三元组中收集所有实体
        all_entities = set()
        for head, rel, tail in self.hrt_triplets:
            all_entities.add(head)
            all_entities.add(tail)

        # 为没有类型的实体分配默认类型
        for entity in all_entities:
            if entity not in self.entity_types:
                # 根据实体名称推断类型
                if any(keyword in entity for keyword in ['技能', '厄咒', '天灾']):
                    self.entity_types[entity] = '技能'
                elif any(keyword in entity for keyword in ['武器', '力量', '能力']):
                    self.entity_types[entity] = '装备'
                else:
                    self.entity_types[entity] = '其他'

        print(f"✓ 识别了 {len(self.entity_types)} 个实体")
        entity_type_stats = defaultdict(int)
        for entity_type in self.entity_types.values():
            entity_type_stats[entity_type] += 1
        for entity_type, count in entity_type_stats.items():
            print(f"  - {entity_type}: {count}")
        print()

    def create_nodes(self):
        """创建所有节点"""
        print("正在创建节点...")

        # 按实体类型分组创建节点
        entity_type_map = defaultdict(list)
        for entity, entity_type in self.entity_types.items():
            entity_type_map[entity_type].append(entity)

        total_nodes = 0
        for entity_type, entities in entity_type_map.items():
            print(f"  创建 {entity_type} 节点: {len(entities)} 个")

            for entity in entities:
                # 创建节点时使用name作为唯一标识
                node = Node(entity_type, name=entity)
                self.graph.merge(node, entity_type, "name")
                self.node_cache[entity] = node
                total_nodes += 1

        print(f"✓ 共创建 {total_nodes} 个节点\n")

    def add_node_attributes(self):
        """为节点添加属性"""
        print("正在添加节点属性...")

        attribute_count = 0
        for entity, attr, value in self.eav_triplets:
            if entity in self.node_cache:
                node = self.node_cache[entity]
                # 将属性名转换为合法的属性键
                attr_key = attr.replace('：', '_').replace(':', '_')
                node[attr_key] = value
                self.graph.push(node)
                attribute_count += 1

        print(f"✓ 添加了 {attribute_count} 个属性\n")

    def create_relationships(self):
        """创建关系"""
        print("正在创建关系...")

        relationship_count = 0
        relationship_stats = defaultdict(int)

        for head, rel, tail in self.hrt_triplets:
            # 确保头尾节点都存在
            if head not in self.node_cache:
                # 如果节点不存在，创建一个默认节点
                head_type = self.entity_types.get(head, '其他')
                head_node = Node(head_type, name=head)
                self.graph.merge(head_node, head_type, "name")
                self.node_cache[head] = head_node

            if tail not in self.node_cache:
                tail_type = self.entity_types.get(tail, '其他')
                tail_node = Node(tail_type, name=tail)
                self.graph.merge(tail_node, tail_type, "name")
                self.node_cache[tail] = tail_node

            # 创建关系
            head_node = self.node_cache[head]
            tail_node = self.node_cache[tail]

            # 将关系名转换为合法的关系类型（移除特殊字符）
            rel_type = rel.replace('：', '_').replace(':', '_').replace(' ', '_')
            relationship = Relationship(head_node, rel_type, tail_node)
            self.graph.merge(relationship)

            relationship_count += 1
            relationship_stats[rel] += 1

        print(f"✓ 共创建 {relationship_count} 个关系")
        print(f"\n关系类型统计:")
        for rel_type, count in sorted(relationship_stats.items(), key=lambda x: -x[1]):
            print(f"  - {rel_type}: {count}")
        print()

    def create_indexes(self):
        """创建索引以提高查询性能"""
        print("正在创建索引...")

        # 为主要实体类型创建索引
        entity_types = set(self.entity_types.values())
        for entity_type in entity_types:
            try:
                # 创建唯一性约束（会自动创建索引）
                cypher = f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{entity_type}) REQUIRE n.name IS UNIQUE"
                self.graph.run(cypher)
                print(f"  ✓ 为 {entity_type} 创建了唯一性约束")
            except Exception as e:
                print(f"  ! 为 {entity_type} 创建约束时出错: {e}")

        print()

    def import_all(self, clear_first=False):
        """执行完整导入流程"""
        print("=" * 60)
        print("DBD知识图谱导入Neo4j")
        print("=" * 60)
        print()

        if clear_first:
            confirm = input("⚠️  确定要清空数据库吗？(yes/no): ")
            if confirm.lower() == 'yes':
                self.clear_database()
            else:
                print("取消清空数据库\n")

        # 加载数据
        self.load_triplets()

        # 提取实体信息
        self.extract_entity_info()

        # 创建节点
        self.create_nodes()

        # 添加属性
        self.add_node_attributes()

        # 创建关系
        self.create_relationships()

        # 创建索引
        self.create_indexes()

        print("=" * 60)
        print("✓ 导入完成！")
        print("=" * 60)

        # 显示统计信息
        self.show_statistics()

    def show_statistics(self):
        """显示图数据库统计信息"""
        print("\n数据库统计:")

        # 节点数量
        node_count = self.graph.run("MATCH (n) RETURN count(n) AS count").data()[0]['count']
        print(f"  总节点数: {node_count}")

        # 关系数量
        rel_count = self.graph.run("MATCH ()-[r]->() RETURN count(r) AS count").data()[0]['count']
        print(f"  总关系数: {rel_count}")

        # 各类型节点数量
        print("\n各类型节点数量:")
        type_query = "MATCH (n) RETURN labels(n)[0] AS type, count(n) AS count ORDER BY count DESC"
        for record in self.graph.run(type_query).data():
            print(f"  - {record['type']}: {record['count']}")

        print()


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='导入DBD知识图谱到Neo4j')
    parser.add_argument('--clear', action='store_true',
                       help='清空数据库后再导入（谨慎使用）')
    args = parser.parse_args()

    try:
        importer = Neo4jImporter()
        importer.import_all(clear_first=args.clear)
    except Exception as e:
        print(f"\n导入过程中出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
