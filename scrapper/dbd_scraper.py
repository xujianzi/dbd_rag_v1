"""
黎明杀机 Wiki 爬虫
目标网站: https://deadbydaylight.fandom.com/zh/wiki/
抓取内容: 求生者、杀手、技能页面，保存为 .txt 文件
"""

import requests
from bs4 import BeautifulSoup
import time
import os
import re
from pathlib import Path

# ─────────────────────────────────────────────
# 配置区（可按需修改）
# ─────────────────────────────────────────────
BASE_URL = "https://deadbydaylight.fandom.com"
LANG_PREFIX = "/zh/wiki/"
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "dbd_data"         # 输出目录
DELAY = 2.0                        # 每次请求间隔秒数，避免被封
VARIANT = "?variant=zh"           # 强制简体中文

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# ─────────────────────────────────────────────
# 预定义的页面列表（中文Wiki的主要角色/技能页）
# ─────────────────────────────────────────────

# 逃生者列表（角色中文名 → Wiki页面名）
SURVIVORS = [
    "德怀特·费菲尔德", "梅格·托马斯", "克劳黛特·莫莱",
    "朴·杰克", "妮娅·卡尔森", "劳丽·斯特罗德",
    "埃斯·维斯孔蒂", "威廉·比尔·奥弗贝克", "凤敏",
    "大卫·金", "昆汀·史密斯", "大卫·泰普",
    "凯特·登森", "亚当·弗朗西斯", "杰夫·约翰森",
    "简·罗梅罗", "阿什利·威廉姆斯", "南茜·惠勒",
    "史蒂夫·哈林顿", "木村唯", "薩麗娜·卡希爾",
    "謝麗爾·梅森", "菲利克斯·里奇特", "伊洛迪·拉科托",
    "李允珍", "吉兒·瓦倫丁", "里昂·S·肯尼迪",
    "米凱拉·里德", "約拿·瓦斯克斯", "淺川陽一",
    "海蒂·考爾", "艾達·王", "蕾貝卡·錢伯斯",
    "維托里奧·托斯卡諾", "塔麗塔·利拉", "雷納托·利拉",
    "加布里埃爾·索瑪", "尼可拉斯·凱奇", "艾倫·雷普莉",
    "艾倫·韋克"
]

# 杀手列表
KILLERS = [
    "陷阱杀手", "幽灵杀手", "电锯杀手",
    "护士", "迈克尔·迈尔斯", "妖巫",
    "医生", "女猎手", "食人魔",
    "梦魇", "门徒", "小丑",
    "怨灵", "军团", "瘟疫",
    "鬼面", "魔王", "鬼武士",
    "死亡槍手", "處刑者", "枯萎者",
    "連體嬰", "騙術師", "Nemesis",
    "地獄修士", "藝術家", "貞子",
    "影魔", "操縱者", "惡騎士",
    "白骨商人", "奇點", "異形",
    "好孩子"
]

# 重要机制/系统页面
MECHANICS = [
    "技能", "求生者", "杀手", "发电机", "钩子",
    "血网", "祭品", "逃生大门", "道具",
    "附加品", "状态系统", "箱子","乌鸦",
    "迷雾","地道","竖锯盒子","柜子","木板","献祭之池","图腾","窗户"
]


# ─────────────────────────────────────────────
# 核心函数
# ─────────────────────────────────────────────

def fetch_page(page_name: str) -> BeautifulSoup | None:
    """抓取单个Wiki页面，返回BeautifulSoup对象"""
    url = BASE_URL + LANG_PREFIX + requests.utils.quote(page_name) + VARIANT
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        resp.encoding = "utf-8"
        print(f"  ✓ 抓取成功: {page_name} ({resp.status_code})")
        return BeautifulSoup(resp.text, "html.parser")
    except requests.exceptions.HTTPError as e:
        print(f"  ✗ HTTP错误: {page_name} → {e}")
        return None
    except requests.exceptions.RequestException as e:
        print(f"  ✗ 网络错误: {page_name} → {e}")
        return None


def extract_text(soup: BeautifulSoup, page_name: str) -> str:
    """从HTML中提取干净的正文文本"""
    # 删除无用标签
    for tag in soup.find_all([
        "script", "style", "nav", "footer", "aside",
        "table.navbox", ".mw-editsection", ".toc",
        ".infobox", ".wikia-ad", ".StickyRail",
        ".page-header__menu", ".notifications-placeholder",
    ]):
        tag.decompose()

    # 找主内容区域（Fandom wiki的标准结构）
    content = (
        soup.find("div", class_="mw-parser-output")
        or soup.find("div", id="mw-content-text")
        or soup.find("div", class_="WikiaArticle")
    )

    if not content:
        return ""

    lines = []
    lines.append(f"【页面标题】{page_name}")
    lines.append("=" * 50)

    for element in content.find_all(["h1", "h2", "h3", "h4", "p", "li", "dd"]):
        text = element.get_text(separator=" ", strip=True)

        # 跳过空白和过短的无意义内容
        if not text or len(text) < 2:
            continue
        # 跳过纯英文或无意义的编辑标注
        if re.match(r"^\[.*\]$", text):
            continue

        # 标题加分隔线，方便阅读
        if element.name in ["h1", "h2"]:
            lines.append(f"\n{'─' * 40}")
            lines.append(f"【{text}】")
            lines.append(f"{'─' * 40}")
        elif element.name in ["h3", "h4"]:
            lines.append(f"\n▶ {text}")
        elif element.name == "li":
            lines.append(f"  • {text}")
        else:
            lines.append(text)

    return "\n".join(lines)


def save_txt(content: str, filename: str, subfolder: str = ""):
    """将文本保存为.txt文件"""
    folder = os.path.join(OUTPUT_DIR, subfolder)
    os.makedirs(folder, exist_ok=True)

    # 文件名清理（去掉非法字符）
    safe_name = re.sub(r'[\\/:*?"<>|]', "_", filename)
    filepath = os.path.join(folder, safe_name + ".txt")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"  → 已保存: {filepath}")
    return filepath


def scrape_list(names: list[str], subfolder: str, label: str):
    """批量抓取一组页面"""
    print(f"\n{'═' * 50}")
    print(f"开始抓取: {label}（共 {len(names)} 个）")
    print(f"{'═' * 50}")

    success, fail = 0, 0

    for i, name in enumerate(names, 1):
        print(f"\n[{i}/{len(names)}] 正在处理: {name}")
        soup = fetch_page(name)

        if soup:
            text = extract_text(soup, name)
            if text.strip():
                save_txt(text, name, subfolder)
                success += 1
            else:
                print(f"  ⚠ 提取内容为空，跳过: {name}")
                fail += 1
        else:
            fail += 1

        # 礼貌延迟
        if i < len(names):
            time.sleep(DELAY)

    print(f"\n{label} 完成: 成功 {success} / 失败 {fail}")
    return success, fail


# ─────────────────────────────────────────────
# 动态发现页面（从分类页抓取所有角色链接）
# ─────────────────────────────────────────────

def get_category_links(category_page: str) -> list[str]:
    """从Wiki分类页中提取所有子页面链接"""
    url = BASE_URL + LANG_PREFIX + "Category:" + requests.utils.quote(category_page) + VARIANT
    print(f"\n正在读取分类页: {url}")

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"  ✗ 读取分类页失败: {e}")
        return []

    links = []
    # Fandom分类页的标准结构
    for a in soup.select(".category-page__members a.category-page__member-link"):
        title = a.get("title") or a.get_text(strip=True)
        if title and "Category:" not in title:
            links.append(title)

    # 备用选择器
    if not links:
        for a in soup.select("#mw-pages a"):
            title = a.get("title") or a.get_text(strip=True)
            if title and ":" not in title:
                links.append(title)

    print(f"  发现 {len(links)} 个页面链接")
    return links


# ─────────────────────────────────────────────
# 主程序
# ─────────────────────────────────────────────

def main():
    print("╔══════════════════════════════════════╗")
    print("║   黎明杀机 Wiki 爬虫  启动            ║")
    print("╚══════════════════════════════════════╝")
    print(f"输出目录: {OUTPUT_DIR}\n")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    total_success = 0
    total_fail = 0

    # ① 抓取求生者
    s, f = scrape_list(SURVIVORS, "survivors", "求生者角色")
    total_success += s; total_fail += f
    time.sleep(5)

    # ② 抓取杀手
    s, f = scrape_list(KILLERS, "killers", "杀手角色")
    total_success += s; total_fail += f
    time.sleep(5)

    # ③ 抓取游戏机制
    s, f = scrape_list(MECHANICS, "mechanics", "游戏机制")
    total_success += s; total_fail += f

    # ④ 可选：动态发现分类下的所有页面（取消注释使用）
    # extra_killers = get_category_links("杀手")
    # if extra_killers:
    #     s, f = scrape_list(extra_killers, "killers_extra", "杀手（动态发现）")
    #     total_success += s; total_fail += f

    print(f"\n{'═' * 50}")
    print(f"全部完成！总计: 成功 {total_success} / 失败 {total_fail}")
    print(f"文件保存在: {os.path.abspath(OUTPUT_DIR)}")
    print(f"{'═' * 50}")


if __name__ == "__main__":
    main()