"""
分析三元组提取结果的统计脚本
"""

import sys
import io
from pathlib import Path
from collections import Counter

# 设置标准输出编码为UTF-8
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def analyze_triplets():
    """分析三元组文件"""
    kg_dir = Path("kg")

    # 读取实体-关系-实体三元组
    hrt_file = kg_dir / "triplets_head_rel_tail.txt"
    with open(hrt_file, 'r', encoding='utf-8') as f:
        hrt_lines = [line.strip().split(' ', 2) for line in f if line.strip()]

    # 读取实体-属性-值三元组
    eav_file = kg_dir / "triplet_enti_attr_value.txt"
    with open(eav_file, 'r', encoding='utf-8') as f:
        eav_lines = [line.strip().split(' ', 2) for line in f if line.strip()]

    print("=" * 60)
    print("DBD知识图谱三元组分析报告")
    print("=" * 60)

    # 统计实体-关系-实体
    print(f"\n【实体-关系-实体三元组】")
    print(f"总数量: {len(hrt_lines)}")

    relations = [rel for _, rel, _ in hrt_lines]
    rel_counter = Counter(relations)
    print(f"\n关系类型统计（共{len(rel_counter)}种）:")
    for rel, count in rel_counter.most_common():
        print(f"  {rel}: {count}次")

    # 统计头实体类型
    heads = [head for head, _, _ in hrt_lines]
    head_counter = Counter(heads)
    print(f"\n出现最多的头实体（Top 10）:")
    for head, count in head_counter.most_common(10):
        print(f"  {head}: {count}次")

    # 统计实体-属性-值
    print(f"\n" + "=" * 60)
    print(f"【实体-属性-值三元组】")
    print(f"总数量: {len(eav_lines)}")

    attributes = [attr for _, attr, _ in eav_lines]
    attr_counter = Counter(attributes)
    print(f"\n属性类型统计（共{len(attr_counter)}种）:")
    for attr, count in attr_counter.most_common():
        print(f"  {attr}: {count}次")

    # 统计实体类型
    entities = [ent for ent, _, _ in eav_lines]
    entity_counter = Counter(entities)
    print(f"\n出现最多的实体（Top 10）:")
    for entity, count in entity_counter.most_common(10):
        print(f"  {entity}: {count}次")

    # 分类统计
    print(f"\n" + "=" * 60)
    print(f"【按角色类型统计】")

    # 统计杀手、幸存者、游戏机制
    killers = set()
    survivors = set()
    mechanics = set()

    for entity, attr, value in eav_lines:
        if attr == '角色类型':
            if value == '杀手':
                killers.add(entity)
            elif value == '幸存者':
                survivors.add(entity)
        elif attr == '对象类型' and value == '游戏机制':
            mechanics.add(entity)

    print(f"杀手数量: {len(killers)}")
    print(f"幸存者数量: {len(survivors)}")
    print(f"游戏机制数量: {len(mechanics)}")

    # 技能统计
    skills = set()
    for entity, attr, value in eav_lines:
        if attr == '技能类型':
            skills.add(entity)

    print(f"技能数量: {len(skills)}")

    # 样例展示
    print(f"\n" + "=" * 60)
    print(f"【三元组样例】")

    print("\n实体-关系-实体样例:")
    for i, (head, rel, tail) in enumerate(hrt_lines[:5], 1):
        print(f"  {i}. ({head}, {rel}, {tail})")

    print("\n实体-属性-值样例:")
    for i, (entity, attr, value) in enumerate(eav_lines[:5], 1):
        print(f"  {i}. ({entity}, {attr}, {value})")

    print("\n" + "=" * 60)
    print("分析完成！")
    print("=" * 60)


if __name__ == "__main__":
    analyze_triplets()
