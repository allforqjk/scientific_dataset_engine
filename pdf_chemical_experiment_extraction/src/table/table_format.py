from string import Template
from src.llm.Qwen3Client import QwenClient


# system prompt template
system_prompt_template = Template("""
You are an expert in HTML table structural and semantic pattern recognition.
Your task is to classify the given HTML table into one of the predefined types (type1 to type9) based on BOTH:
- **Structural patterns**: use of <thead>, <tbody>, rowspan, colspan, nested headers, grouped rows/columns, etc.
- **Semantic layout cues**: presence of specific header keywords (e.g., "Total", "Subcategory"), hierarchical labeling, or repeated condition blocks that imply a known template.

The exact definitions of each type are provided below in $type_list.
Each type has a canonical example and a clear structural+semantic signature.

Rules:
1. Match the table to the type whose **canonical structure AND typical semantic pattern** best aligns.
2. Minor variations (e.g., extra whitespace, different text content but same layout logic) are acceptable.
3. If the table does not clearly fit any defined type, return "unknown".

Return ONLY the type string: "type1", "type2", ..., "type9", or "unknown".
Do NOT explain, add punctuation, or output anything else.
""")

# user prompt template
user_prompt_template = Template("""
Here is an HTML table:

$html_table

Determine its structural type according to the system prompt rules.
Return only the type string: "type1" to "type9" or "unknown".
""")

# 构建 type_list 字符串，包含 description
type_list_str = "\n\n".join([
    f"{t['type']}:\nDescription: {t['description']}\nHTML:\n{t['html']}"
    for t in table_types
])

# 填充 system prompt
system_prompt = system_prompt_template.substitute(type_list=type_list_str)


def analysis_table_format_template(html_table: str) -> str:
    """
    分析 HTML 表格的结构类型。

    参数:
        html_table (str): 输入的 HTML 表格字符串。

    返回:
        str: 表格的结构类型，"type1" 到 "type9" 或 "unknown"。
    """
    # 填充 user prompt
    user_prompt = user_prompt_template.substitute(html_table=html_table)

    # 调用 LLM 进行分析（示例使用 QwenClient）
    client = QwenClient()
    response = client.simple_chat(
        system_prompt=system_prompt,
        user_message=user_prompt
    )
    table_type = response.strip()
    return table_type
