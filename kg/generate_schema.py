"""
从三元组文件生成知识图谱schema
"""

import json
import sys
import io
from pathlib import Path
from collections import defaultdict

# 设置标准输出编码为UTF-8
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def generate_schema():
    """生成知识图谱schema"""
    kg_dir = Path("kg")

    # 读取实体-关系-实体三元组
    hrt_file = kg_dir / "triplets_head_rel_tail.txt"
    with open(hrt_file, 'r', encoding='utf-8') as f:
        hrt_triplets = [line.strip().split(' ', 2) for line in f if line.strip()]

    # 读取实体-属性-值三元组
    eav_file = kg_dir / "triplet_enti_attr_value.txt"
    with open(eav_file, 'r', encoding='utf-8') as f:
        eav_triplets = [line.strip().split(' ', 2) for line in f if line.strip()]

    # 收集所有实体及其类型
    entities = {}  # entity_name -> entity_type
    entity_types = set()

    # 从EAV三元组中提取实体类型
    for entity, attr, value in eav_triplets:
        if attr == '角色类型' or attr == '对象类型':
            entities[entity] = value
            entity_types.add(value)

    # 收集所有关系
    relations = set()
    relation_details = defaultdict(lambda: {'count': 0, 'examples': []})

    for head, rel, tail in hrt_triplets:
        relations.add(rel)
        relation_details[rel]['count'] += 1
        if len(relation_details[rel]['examples']) < 3:
            relation_details[rel]['examples'].append({
                'head': head,
                'tail': tail
            })

    # 收集所有属性
    attributes = set()
    attribute_details = defaultdict(lambda: {'count': 0, 'examples': []})

    for entity, attr, value in eav_triplets:
        attributes.add(attr)
        attribute_details[attr]['count'] += 1
        if len(attribute_details[attr]['examples']) < 3:
            attribute_details[attr]['examples'].append({
                'entity': entity,
                'value': value
            })

    # 构建schema
    schema = {
        'version': '1.0',
        'description': 'DBD (Dead by Daylight) 知识图谱 Schema',
        'statistics': {
            'total_entities': len(entities),
            'total_relations': len(hrt_triplets),
            'total_attributes': len(eav_triplets),
            'entity_types_count': len(entity_types),
            'relation_types_count': len(relations),
            'attribute_types_count': len(attributes)
        },
        'entity_types': [],
        'relations': [],
        'attributes': []
    }

    # 添加实体类型详情
    entity_type_stats = defaultdict(int)
    for entity_type in entities.values():
        entity_type_stats[entity_type] += 1

    for entity_type in sorted(entity_types):
        schema['entity_types'].append({
            'name': entity_type,
            'count': entity_type_stats[entity_type],
            'description': get_entity_type_description(entity_type)
        })

    # 添加关系详情
    for relation in sorted(relations):
        schema['relations'].append({
            'name': relation,
            'count': relation_details[relation]['count'],
            'examples': relation_details[relation]['examples'],
            'description': get_relation_description(relation)
        })

    # 添加属性详情
    for attribute in sorted(attributes):
        schema['attributes'].append({
            'name': attribute,
            'count': attribute_details[attribute]['count'],
            'examples': attribute_details[attribute]['examples'],
            'description': get_attribute_description(attribute)
        })

    # 保存schema
    schema_file = kg_dir / 'kg_schema.json'
    with open(schema_file, 'w', encoding='utf-8') as f:
        json.dump(schema, f, ensure_ascii=False, indent=2)

    print(f"Schema已生成: {schema_file}")
    print(f"\n统计信息:")
    print(f"  实体类型: {len(entity_types)}")
    print(f"  关系类型: {len(relations)}")
    print(f"  属性类型: {len(attributes)}")
    print(f"  总实体数: {len(entities)}")
    print(f"  总关系数: {len(hrt_triplets)}")
    print(f"  总属性数: {len(eav_triplets)}")

    return schema


def get_entity_type_description(entity_type):
    """获取实体类型描述"""
    descriptions = {
        '杀手': '游戏中的反派角色，负责追捕和献祭逃生者',
        '幸存者': '游戏中的正派角色，需要修理发电机并逃离',
        '游戏机制': '游戏中的各种机制和交互对象'
    }
    return descriptions.get(entity_type, '')


def get_relation_description(relation):
    """获取关系描述"""
    descriptions = {
        '类型': '实体的类型分类',
        '拥有技能': '角色拥有的技能',
        '归属角色': '技能归属的角色',
        '使用武器': '杀手使用的武器',
        '使用力量': '杀手使用的特殊能力',
        '本名为': '角色的真实姓名',
        '可以修理': '逃生者可以修理的对象',
        '可以破坏': '杀手可以破坏的对象',
        '可以挂钩': '杀手可以执行的动作',
        '可以被挂在': '逃生者被挂的位置',
        '可以解救队友从': '逃生者救援队友的位置',
        '激活后开启': '游戏机制的连锁效果'
    }
    return descriptions.get(relation, '')


def get_attribute_description(attribute):
    """获取属性描述"""
    descriptions = {
        '角色类型': '角色的类型（杀手/幸存者）',
        '对象类型': '对象的类型分类',
        '技能类型': '技能的类型（杀手技能/幸存者技能）',
        '难度等级': '角色的上手难度',
        '本名': '角色的真实姓名',
        '武器': '杀手使用的武器',
        '特殊能力': '杀手的特殊能力',
        '解锁等级': '技能解锁所需的等级',
        '定位类型': '角色的定位和特点',
        '完整修理耗时': '完整修理所需时间',
        '最大同时修理人数': '可同时修理的最大人数',
        '技能检验失败惩罚': '技能检验失败的惩罚',
        '等级数量': '技能等级的数量',
        'I级稀有度': '一级技能的稀有度',
        'II级稀有度': '二级技能的稀有度',
        'III级稀有度': '三级技能的稀有度',
        '第一阶段时间': '第一阶段持续时间',
        '第二阶段时间': '第二阶段持续时间',
        '自我脱钩概率': '自我脱钩的成功概率'
    }
    return descriptions.get(attribute, '')


if __name__ == '__main__':
    generate_schema()
