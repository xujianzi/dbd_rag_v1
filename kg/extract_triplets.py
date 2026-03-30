"""
DBD知识图谱三元组提取脚本
基于方案3（混合方案）提取实体-关系-实体和实体-属性-值三元组
"""

import os
import re
import sys
from pathlib import Path
from typing import List, Tuple, Set

# 设置标准输出编码为UTF-8
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


class TripletExtractor:
    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        self.head_rel_tail_triplets: Set[Tuple[str, str, str]] = set()
        self.entity_attr_value_triplets: Set[Tuple[str, str, str]] = set()

    def extract_from_file(self, file_path: Path, category: str):
        """从单个文件中提取三元组"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # 获取角色/机制名称（从文件名或页面标题）
            entity_name = self._extract_entity_name(content, file_path)
            if not entity_name:
                return

            # 根据类别提取不同的信息
            if category == 'killers':
                self._extract_killer_triplets(entity_name, content)
            elif category == 'survivors':
                self._extract_survivor_triplets(entity_name, content)
            elif category == 'mechanics':
                self._extract_mechanic_triplets(entity_name, content)

        except Exception as e:
            print(f"处理文件 {file_path} 时出错: {e}")

    def _extract_entity_name(self, content: str, file_path: Path) -> str:
        """提取实体名称"""
        # 尝试从【页面标题】提取
        title_match = re.search(r'【页面标题】(.+?)(?:\n|==)', content)
        if title_match:
            return title_match.group(1).strip()
        # 否则使用文件名
        return file_path.stem

    def _extract_killer_triplets(self, killer_name: str, content: str):
        """提取杀手相关的三元组"""
        # 基本关系：类型
        self.head_rel_tail_triplets.add((killer_name, '类型', '杀手'))
        self.entity_attr_value_triplets.add((killer_name, '角色类型', '杀手'))

        # 提取本名
        real_name_patterns = [
            r'本名[为是\s]+(.+?)[，,\s]',
            r'本名[为是\s]+([^\s，,。]+)',
        ]
        for pattern in real_name_patterns:
            match = re.search(pattern, content)
            if match:
                real_name = match.group(1).strip()
                self.head_rel_tail_triplets.add((killer_name, '本名为', real_name))
                self.entity_attr_value_triplets.add((killer_name, '本名', real_name))
                break

        # 提取难度等级
        difficulty_match = re.search(r'难度等[級级][：:]\s*([^\s(（]+)', content)
        if difficulty_match:
            difficulty = difficulty_match.group(1).strip()
            self.entity_attr_value_triplets.add((killer_name, '难度等级', difficulty))

        # 提取定位/特点
        if '控场型' in content:
            self.entity_attr_value_triplets.add((killer_name, '定位类型', '控场型'))
        if '高机动性' in content:
            self.entity_attr_value_triplets.add((killer_name, '定位类型', '高机动性'))

        # 提取技能
        self._extract_skills(killer_name, content, '杀手')

        # 提取武器
        weapon_patterns = [
            r'武器[：:]\s*([^\s\n【]+)',
            r'▶\s*武器[：:]\s*([^\s\n【]+)',
        ]
        for pattern in weapon_patterns:
            match = re.search(pattern, content)
            if match:
                weapon = match.group(1).strip()
                self.head_rel_tail_triplets.add((killer_name, '使用武器', weapon))
                self.entity_attr_value_triplets.add((killer_name, '武器', weapon))
                break

        # 提取力量/能力
        power_patterns = [
            r'力量[：:]\s*([^\s\n【]+)',
            r'▶\s*力量[：:]\s*([^\s\n【]+)',
        ]
        for pattern in power_patterns:
            match = re.search(pattern, content)
            if match:
                power = match.group(1).strip()
                self.head_rel_tail_triplets.add((killer_name, '使用力量', power))
                self.entity_attr_value_triplets.add((killer_name, '特殊能力', power))
                break

    def _extract_survivor_triplets(self, survivor_name: str, content: str):
        """提取幸存者相关的三元组"""
        # 基本关系：类型
        self.head_rel_tail_triplets.add((survivor_name, '类型', '幸存者'))
        self.entity_attr_value_triplets.add((survivor_name, '角色类型', '幸存者'))

        # 提取难度等级
        difficulty_match = re.search(r'难度等[級级][：:]\s*([^\s(（]+)', content)
        if difficulty_match:
            difficulty = difficulty_match.group(1).strip()
            self.entity_attr_value_triplets.add((survivor_name, '难度等级', difficulty))

        # 提取定位
        if '团队支援' in content or '团队合作' in content:
            self.entity_attr_value_triplets.add((survivor_name, '定位类型', '团队支援'))
        if '领袖' in content or '领导' in content:
            self.entity_attr_value_triplets.add((survivor_name, '定位类型', '团队领袖'))

        # 提取技能
        self._extract_skills(survivor_name, content, '幸存者')

    def _extract_mechanic_triplets(self, mechanic_name: str, content: str):
        """提取游戏机制相关的三元组"""
        # 标记为游戏机制
        self.head_rel_tail_triplets.add((mechanic_name, '类型', '游戏机制'))
        self.entity_attr_value_triplets.add((mechanic_name, '对象类型', '游戏机制'))

        # 发电机相关
        if mechanic_name == '发电机':
            # 修理时间
            if '90秒' in content or '90 秒' in content:
                self.entity_attr_value_triplets.add((mechanic_name, '完整修理耗时', '90秒'))

            # 最大修理人数
            max_repair_match = re.search(r'最多[可以有]*\s*(\d+)[名个]', content)
            if max_repair_match:
                num = max_repair_match.group(1)
                self.entity_attr_value_triplets.add((mechanic_name, '最大同时修理人数', f'{num}人'))

            # 关系
            self.head_rel_tail_triplets.add(('幸存者', '可以修理', mechanic_name))
            self.head_rel_tail_triplets.add(('杀手', '可以破坏', mechanic_name))
            self.head_rel_tail_triplets.add((mechanic_name, '激活后开启', '逃生大门'))

            # 技能检验失败惩罚
            penalty_match = re.search(r'丢失\s*(\d+)%', content)
            if penalty_match:
                penalty = penalty_match.group(1)
                self.entity_attr_value_triplets.add((mechanic_name, '技能检验失败惩罚', f'{penalty}%进度损失'))

        # 钩子相关
        elif mechanic_name == '钩子':
            # 阶段时间
            if '60秒' in content or '60 秒' in content:
                self.entity_attr_value_triplets.add((mechanic_name, '第一阶段时间', '60秒'))
                self.entity_attr_value_triplets.add((mechanic_name, '第二阶段时间', '60秒'))

            # 自我脱钩概率
            escape_match = re.search(r'(\d+)%.*?成功[几概]率', content)
            if escape_match:
                prob = escape_match.group(1)
                self.entity_attr_value_triplets.add((mechanic_name, '自我脱钩概率', f'{prob}%'))

            # 关系
            self.head_rel_tail_triplets.add(('杀手', '可以挂钩', mechanic_name))
            self.head_rel_tail_triplets.add(('幸存者', '可以被挂在', mechanic_name))
            self.head_rel_tail_triplets.add(('幸存者', '可以解救队友从', mechanic_name))

        # 技能相关
        elif mechanic_name == '技能':
            # 等级系统
            self.entity_attr_value_triplets.add((mechanic_name, '等级数量', '3个等级'))

            # 稀有度
            self.entity_attr_value_triplets.add((mechanic_name, 'I级稀有度', '不常见'))
            self.entity_attr_value_triplets.add((mechanic_name, 'II级稀有度', '稀少'))
            self.entity_attr_value_triplets.add((mechanic_name, 'III级稀有度', '罕见'))

    def _extract_skills(self, entity_name: str, content: str, entity_type: str):
        """提取技能信息"""
        # 提取专属技能列表
        skill_patterns = [
            r'专属[的]*技能[包括：:]*\s*([^\s，。、]+?)\s*[、，]\s*([^\s，。、]+?)\s*[与和、，]\s*([^\s，。、]+?)\s*[，。\n]',
            r'可传授技能[包括：:]*\s*([^\s，。、]+?)\s*[、，]\s*([^\s，。、]+?)\s*[与和、，]\s*([^\s，。、]+?)\s*[，。\n]',
        ]

        for pattern in skill_patterns:
            match = re.search(pattern, content)
            if match:
                for i in range(1, 4):
                    skill_name = match.group(i).strip()
                    # 过滤掉明显不是技能名称的内容
                    if len(skill_name) < 2 or len(skill_name) > 10:
                        continue
                    if '。' in skill_name or '，' in skill_name or '的' in skill_name:
                        continue

                    # 添加关系三元组
                    self.head_rel_tail_triplets.add((entity_name, '拥有技能', skill_name))
                    self.head_rel_tail_triplets.add((skill_name, '归属角色', entity_name))

                    # 添加属性三元组
                    self.entity_attr_value_triplets.add((skill_name, '技能类型', f'{entity_type}技能'))
                break

        # 提取技能解锁等级（专门提取技能列表中的带等级的技能）
        skill_level_pattern = r'•\s+([^\s—]+?)\s+——\s+(\d+)级解锁'
        for match in re.finditer(skill_level_pattern, content):
            skill_name = match.group(1).strip()
            level = match.group(2)

            # 添加关系三元组
            self.head_rel_tail_triplets.add((entity_name, '拥有技能', skill_name))
            self.head_rel_tail_triplets.add((skill_name, '归属角色', entity_name))

            # 添加属性三元组
            self.entity_attr_value_triplets.add((skill_name, '技能类型', f'{entity_type}技能'))
            self.entity_attr_value_triplets.add((skill_name, '解锁等级', f'{level}级'))

    def extract_all(self):
        """遍历所有文件并提取三元组"""
        categories = ['killers', 'survivors', 'mechanics']

        for category in categories:
            category_dir = self.data_dir / category
            if not category_dir.exists():
                print(f"警告: 目录 {category_dir} 不存在")
                continue

            print(f"处理 {category} 目录...")
            txt_files = list(category_dir.glob('*.txt'))

            for file_path in txt_files:
                print(f"  - 提取 {file_path.name}")
                self.extract_from_file(file_path, category)

        print(f"\n提取完成！")
        print(f"实体-关系-实体三元组数量: {len(self.head_rel_tail_triplets)}")
        print(f"实体-属性-值三元组数量: {len(self.entity_attr_value_triplets)}")

    def save_triplets(self, output_dir: str):
        """保存三元组到文件"""
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)

        # 保存实体-关系-实体三元组
        hrt_file = output_path / 'triplets_head_rel_tail.txt'
        with open(hrt_file, 'w', encoding='utf-8') as f:
            for head, rel, tail in sorted(self.head_rel_tail_triplets):
                f.write(f"{head} {rel} {tail}\n")
        print(f"保存实体-关系-实体三元组到: {hrt_file}")

        # 保存实体-属性-值三元组
        eav_file = output_path / 'triplet_enti_attr_value.txt'
        with open(eav_file, 'w', encoding='utf-8') as f:
            for entity, attr, value in sorted(self.entity_attr_value_triplets):
                f.write(f"{entity} {attr} {value}\n")
        print(f"保存实体-属性-值三元组到: {eav_file}")


def main():
    """主函数"""
    # 设置路径
    data_dir = "dbd_data"
    output_dir = "kg"

    # 创建提取器
    extractor = TripletExtractor(data_dir)

    # 提取三元组
    extractor.extract_all()

    # 保存结果
    extractor.save_triplets(output_dir)

    print("\n三元组提取完成！")


if __name__ == "__main__":
    main()
