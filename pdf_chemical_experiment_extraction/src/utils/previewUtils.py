import re
from bs4 import BeautifulSoup


def strip_code_fence(text: str) -> str:
    """
    去除 LLM 返回结果最外层的 ```、```json、```html 等 code fence
    """
    if not text:
        return ""

    cleaned = text.strip()

    # 匹配 ```lang\n ... \n```
    fence_pattern = r'^```(?:json|html|xml|text)?\s*([\s\S]*?)\s*```$'
    match = re.match(fence_pattern, cleaned, flags=re.IGNORECASE)
    if match:
        return match.group(1).strip()

    return cleaned


def extract_last_n_trs(html: str, n: int = 4) -> str:
    """
    提取 HTML <table> 中末尾 n 个 <tr>，保留 table 结构
    """
    html = strip_code_fence(html)
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        return ""

    rows = table.find_all("tr")
    selected_rows = rows[-n:] if n > 0 else []

    new_soup = BeautifulSoup("<table></table>", "html.parser")
    new_table = new_soup.table

    for row in selected_rows:
        new_table.append(row)

    return str(new_table)

def extract_first_n_trs(html: str, n: int = 4) -> str:
    """
    提取 HTML <table> 中开头 n 个 <tr>，保留 table 结构
    """
    html = strip_code_fence(html)
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        return ""

    rows = table.find_all("tr")
    selected_rows = rows[:n] if n > 0 else []

    new_soup = BeautifulSoup("<table></table>", "html.parser")
    new_table = new_soup.table

    for row in selected_rows:
        new_table.append(row)

    return str(new_table)

def normalize_html_whitespace(html: str) -> str:
    """
    压缩 HTML 中无意义的换行和多余空白
    不破坏标签结构
    """
    html = strip_code_fence(html)

    # 标签之间的换行 → 单空格
    html = re.sub(r'>\s+<', '><', html)

    # 文本内部连续空白压缩
    html = re.sub(r'\s{2,}', ' ', html)

    return html.strip()


def get_first_n_json_records(parsed_data, n: int = 4):
    """
    获取 JSON（list）开头 n 条
    """
    if not isinstance(parsed_data, list):
        return parsed_data

    return parsed_data[:n]


def get_last_n_json_records(parsed_data, n: int = 4):
    """
    获取 JSON（list）末尾 n 条
    """
    if not isinstance(parsed_data, list):
        return parsed_data

    return parsed_data[-n:] if len(parsed_data) > n else parsed_data
