# DBD 知识图谱项目

本项目从DBD（黎明杀机）游戏文本数据中提取三元组，构建知识图谱并导入Neo4j图数据库。

## 📁 项目结构

```
kg/
├── triplets_head_rel_tail.txt    # 实体-关系-实体三元组（311条）
├── triplet_enti_attr_value.txt   # 实体-属性-值三元组（299条）
├── kg_schema.json                # 知识图谱schema定义
└── test_connect.py               # Neo4j连接测试

根目录/
├── extract_triplets.py           # 三元组提取脚本
├── generate_schema.py            # Schema生成脚本
├── import_to_neo4j.py            # Neo4j导入脚本
├── query_neo4j.py                # Neo4j查询演示脚本
└── analyze_triplets.py           # 三元组统计分析脚本
```

## 📊 数据统计

### 知识图谱规模
- **实体总数**: 234个
  - 杀手: 33个
  - 幸存者: 31个
  - 游戏机制: 18个
  - 技能: 71个
  - 其他: 81个

- **关系总数**: 311个
  - 12种关系类型

- **属性总数**: 299个
  - 19种属性类型

### 实体类型
1. **杀手** (33个)
   - 包含本名、难度等级、武器、特殊能力等属性
   - 关联专属技能

2. **幸存者** (31个)
   - 包含难度等级、定位类型等属性
   - 关联专属技能

3. **游戏机制** (18个)
   - 发电机、钩子、技能、道具等
   - 包含详细的游戏数值

### 关系类型
| 关系名称 | 数量 | 说明 |
|---------|------|------|
| 类型 | 82 | 实体类型分类 |
| 归属角色 | 71 | 技能归属的角色 |
| 拥有技能 | 71 | 角色拥有的技能 |
| 使用力量 | 29 | 杀手的特殊能力 |
| 使用武器 | 28 | 杀手使用的武器 |
| 本名为 | 24 | 角色的真实姓名 |

### 属性类型
- 角色类型、难度等级、本名、武器、特殊能力
- 技能类型、解锁等级、定位类型
- 游戏机制的详细数值参数

## 🚀 使用方法

### 1. 环境配置

确保安装了所需依赖：
```bash
pip install py2neo python-dotenv
```

配置 `.env` 文件：
```env
NEO4J_URL=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
```
客户端进入 http://localhost:7474

### 2. 提取三元组

从原始数据中提取三元组：
```bash
python extract_triplets.py
```

这会生成两个文件：
- `kg/triplets_head_rel_tail.txt`
- `kg/triplet_enti_attr_value.txt`

### 3. 生成Schema

生成知识图谱schema定义：
```bash
python generate_schema.py
```

这会生成 `kg/kg_schema.json` 文件。

### 4. 分析三元组

查看三元组统计信息：
```bash
python analyze_triplets.py
```

### 5. 导入Neo4j

将三元组导入Neo4j数据库：

```bash
# 不清空数据库（增量导入）
python import_to_neo4j.py

# 清空数据库后导入（全量导入）
python import_to_neo4j.py --clear
```

导入过程包括：
1. 创建节点（按实体类型分类）
2. 添加节点属性
3. 创建关系
4. 创建索引和约束

### 6. 查询数据

使用查询脚本验证数据：
```bash
python query_neo4j.py
```

或在Python中使用：
```python
from query_neo4j import Neo4jQuery

querier = Neo4jQuery()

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
```

## 🔍 Cypher查询示例

### 查询杀手及其技能
```cypher
MATCH (k:杀手)-[:拥有技能]->(s)
RETURN k.name AS killer, collect(s.name) AS skills
ORDER BY killer
```

### 查询某个技能的详细信息
```cypher
MATCH (skill {name: "携手合作"})-[:归属角色]->(c)
RETURN skill, c
```

### 查询发电机相关的所有关系
```cypher
MATCH (m:游戏机制 {name: "发电机"})-[r]-(other)
RETURN m, r, other
```

### 查询所有简单难度的角色
```cypher
MATCH (n)
WHERE n.难度等级 = "简单" OR n.难度等级 = "容易"
RETURN labels(n)[0] AS type, n.name AS name, n.难度等级 AS difficulty
```

### 查询杀手的武器和力量
```cypher
MATCH (k:杀手)-[r:使用武器|使用力量]->(w)
RETURN k.name AS killer, type(r) AS relation, w.name AS equipment
ORDER BY k.name
```

## 📝 三元组格式说明

### 实体-关系-实体 (triplets_head_rel_tail.txt)
格式：`头实体 关系 尾实体`

示例：
```
陷阱杀手 使用武器 砍肉刀
陷阱杀手 拥有技能 恐慌降临
发电机 激活后开启 逃生大门
```

### 实体-属性-值 (triplet_enti_attr_value.txt)
格式：`实体 属性 值`

示例：
```
陷阱杀手 难度等级 简单
陷阱杀手 本名 埃文·迈克米伦
发电机 完整修理耗时 90秒
```

## 🎯 应用场景

1. **游戏百科问答系统**
   - "陷阱杀手有哪些技能？"
   - "发电机需要多久才能修好？"

2. **角色推荐系统**
   - 根据难度推荐适合新手的角色
   - 根据技能特点推荐角色搭配

3. **数据分析**
   - 统计各类型角色的数量分布
   - 分析技能的使用频率

4. **知识图谱可视化**
   - 在Neo4j浏览器中可视化角色关系
   - 展示技能归属关系网络

## 🛠️ 扩展功能

### 添加新的关系类型
在 `extract_triplets.py` 中添加提取规则：
```python
def _extract_custom_relation(self, entity_name, content):
    # 自定义提取逻辑
    pass
```

### 添加新的属性
在 `_extract_*_triplets` 方法中添加：
```python
self.entity_attr_value_triplets.add((entity_name, '新属性', value))
```

### 自定义查询
继承 `Neo4jQuery` 类添加新的查询方法。

## 📚 参考资料

- [Neo4j Python Driver](https://neo4j.com/docs/api/python-driver/current/)
- [Py2neo Documentation](https://py2neo.org/)
- [Cypher Query Language](https://neo4j.com/docs/cypher-manual/current/)

## ⚠️ 注意事项

1. **数据清理**: 使用 `--clear` 参数会删除数据库中的所有数据，请谨慎使用
2. **编码问题**: 所有文本文件使用UTF-8编码
3. **连接配置**: 确保Neo4j服务正在运行且连接配置正确
4. **索引优化**: 首次导入后建议等待索引创建完成再进行大量查询

## 📄 License

MIT License
