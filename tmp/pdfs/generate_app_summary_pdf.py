from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

out_path = Path('output/pdf/dbd_rag_v1_app_summary_zh.pdf')
out_path.parent.mkdir(parents=True, exist_ok=True)

pdfmetrics.registerFont(TTFont('SimHei', r'C:\Windows\Fonts\simhei.ttf'))

w, h = A4
c = canvas.Canvas(str(out_path), pagesize=A4)

left = 42
right = w - 42
y = h - 38

c.setFillColor(colors.HexColor('#1f2937'))
c.setFont('SimHei', 16)
c.drawString(left, y, 'DBD RAG V1 应用一页概览')
y -= 12
c.setStrokeColor(colors.HexColor('#d1d5db'))
c.setLineWidth(0.8)
c.line(left, y, right, y)
y -= 18

body_size = 9.6
line_h = 13


def heading(text):
    global y
    c.setFillColor(colors.HexColor('#111827'))
    c.setFont('SimHei', 11.2)
    c.drawString(left, y, text)
    y -= line_h


def line(text, indent=0):
    global y
    c.setFillColor(colors.HexColor('#374151'))
    c.setFont('SimHei', body_size)
    c.drawString(left + indent, y, text)
    y -= line_h

heading('1) 是什么')
line('该项目是一个面向《黎明杀机》(DBD) 的中文知识处理实验仓库。')
line('它包含 Wiki 抓取、三元组抽取、Neo4j 知识图谱导入与 BM25 检索原型。')
y -= 4

heading('2) 面向谁')
line('主要用户：希望构建 DBD 问答/检索系统的开发者、数据工程学习者与知识图谱实践者。')
y -= 4

heading('3) 做什么（关键功能）')
line('- 抓取 Fandom 中文 Wiki 页面并清洗文本，按角色/机制落盘为 txt。', 8)
line('- 遍历 dbd_data 文本并抽取两类三元组：实体-关系-实体、实体-属性-值。', 8)
line('- 根据三元组生成 kg_schema.json，统计实体/关系/属性类型。', 8)
line('- 将三元组导入 Neo4j：建点、写属性、建关系、创建唯一约束。', 8)
line('- 提供查询脚本，按杀手/幸存者/技能/机制读取图谱信息。', 8)
line('- 基于 jieba + rank-bm25 实现本地文本检索，返回 top-k 文档。', 8)
line('- FastAPI 仅在依赖中声明；可运行的 API 服务入口 Not found in repo。', 8)
y -= 4

heading('4) 如何工作（仅基于仓库证据）')
line('数据流：Wiki (scrapper/dbd_scraper.py) -> dbd_data/*.txt -> kg/extract_triplets.py', 8)
line('-> kg/triplets_*.txt + kg_schema.json -> kg/import_to_neo4j.py -> Neo4j', 8)
line('并行检索流：dbd_data/*.txt -> rag/bm25_rag.py -> BM25 top-k 结果。', 8)
line('组件：爬虫层、三元组抽取层、Schema/分析层、图数据库导入与查询层、BM25 检索层。', 8)
y -= 4

heading('5) 如何运行（最小启动步骤）')
line('1. 安装依赖：uv sync（或 pip 安装 pyproject.toml 中依赖）。', 8)
line('2. 配置 Neo4j 连接：.env 中设置 NEO4J_URL/NEO4J_USER/NEO4J_PASSWORD。', 8)
line('3. 生成图谱数据：python kg/extract_triplets.py', 8)
line('4. 生成 schema：python kg/generate_schema.py', 8)
line('5. 导入 Neo4j：python kg/import_to_neo4j.py（全量清空导入可加 --clear）', 8)
line('6. 验证查询：python kg/query_neo4j.py；文本检索示例：python rag/bm25_rag.py', 8)

c.showPage()
c.save()
print(out_path)
