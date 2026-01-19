from bs4 import BeautifulSoup
import json
import os
from string import Template
from src.llm.Qwen3Client import QwenClient

# 获取最末尾的n个解析后的结果
def get_last_n_records(parsed_data, n=4):
    if len(parsed_data) <= n:
        return parsed_data
    return parsed_data[-n:]

def extract_last_n_trs(html: str, n: int = 4) -> str:
    """提取 HTML 表格的后 n 个 <tr> 行，保留 table 结构"""
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        return ""

    # 取所有 tr，再取后 n 个
    rows = table.find_all("tr")
    last_rows = rows[-n:] if n > 0 else []

    # 构建新表格
    new_soup = BeautifulSoup("<table></table>", "html.parser")
    new_table = new_soup.table
    for row in last_rows:
        new_table.append(row)

    return str(new_table)

def fill_table_data(merged_tables_with_header) -> dict:
    client = QwenClient()
    table_data = merged_tables_with_header['merged_tables']
    for table in table_data:
        table_caption = table['table_caption']
        table_header = table['inferred_schema']
        previous_data = []
        previous_html = ""
        num = 0
        table_contents = table['table_content']
        for table_content in table_contents:
            len_header = len(table_header)
            if num == 0:
                prompt = user_prompt_for_fill_table_first.substitute(
                    len_header=len_header,
                    caption=table_caption,
                    header=json.dumps(table_header),
                    html_content=table_content['mineru_content']
                )
            else:
                prompt = user_prompt_for_fill_table_continuation.substitute(
                    len_header=len_header,
                    caption=table_caption,
                    header=json.dumps(table_header),
                    prev_extracted_rows=json.dumps(
                        get_last_n_records(previous_data, n=4)),
                    prev_html_snippet=extract_last_n_trs(
                        previous_html, n=4),
                    current_html=table_content['mineru_content']
                )
            num += 1
            response = client.simple_chat(
                system_prompt=system_prompt_for_fill_table,
                user_message=prompt
            )
            table_content['filled_table'] = json.loads(response)
            previous_data = table_content['filled_table']
            previous_html = table_content['mineru_content']
            header_lenght = len(table_header)
            filled_data_length = len(table_content['filled_table'][0]) if len(
                table_content['filled_table']) > 0 else 0
            if len(table_content['filled_table']) > 0 and header_lenght != filled_data_length:
                print("Warning: Header length and filled data length do not match for table caption:", table_caption,"and table content index:", num-1)
    return merged_tables_with_header



system_prompt_for_fill_table = '''
You are a scientific data extraction engine specialized in converting tabular data from physical chemistry literature into structured, analysis-ready JSON records.
'''

user_prompt_for_fill_table_first = Template('''
You are a precise data aligner for scientific tables.

Inputs:
- Caption: "$caption"
- Header: a list of $len_header field identifiers: $header
- HTML table: $html_content

Task: Output a JSON array where each row contains exactly $len_header string values, in the same order as the header.

Rules:
1. **Preserve all text exactly** — no modification, cleaning, or interpretation.

2. **Use only two sources**:
   - The HTML table's data rows (skip header/group rows)
   - The caption (for global metadata that applies to all rows)

3. **For each field in the header**:
   - If the field corresponds to a column in the HTML table (by semantic similarity of its name to the HTML column header), use the cell value from that column.
   - If the field is not represented as a column but can be inferred globally from the caption (e.g., a temperature, pressure, or condition mentioned once), use that value for every row.
   - If the field has no source, output an empty string ("").

4. **Do not assume positional correspondence** between HTML columns and header fields. Match by meaning, not index.

5. **Every output row must have exactly $len_header elements**. Verify the count.

6. **Output ONLY a valid JSON array of arrays** — no other text, no markdown.

Now generate the result.
''')


user_prompt_for_fill_table_continuation = Template('''
You are a precise scientific table extractor that handles continued tables across pages and **multiple sub-systems within a single HTML table**.

Inputs:
- Current table caption: "$caption"
- Header (field names in order): $header
- Header length: $len_header
- Previous table's last 4 rows (raw HTML): $prev_html_snippet
- Previous table's last 4 extracted rows (structured): $prev_extracted_rows
- Current table HTML to extract: $current_html

Task: Output a JSON array where each row has exactly $len_header string values, in the exact order of the header.

Rules:
1. **Preserve all text exactly** — no cleaning, conversion, or interpretation.

2. **Field assignment must follow this priority**:
   a) If a field in the header matches (by name semantics) a column header in the current HTML table, use the corresponding cell value.
   b) Else, if the field can be inferred from an **explicit sub-table header within the current HTML** (e.g., a <td colspan> row stating "X + Y (T K)"), **use the system and temperature from the most recent such sub-header above the data row**.
   c) Else, if the field can be inferred from the overall table caption, use that value.
   d) Else, if the field is missing in the current table but was present in the previous table, take its value from the LAST ROW of `prev_extracted_rows` and use it **only until a new sub-table header appears in the current HTML**.
   e) Otherwise, output an empty string ("").

3. **Crucially: The current HTML may contain one or more sub-table sections**, each introduced by a row like:
      <tr><td colspan="N">System Name (T K)</td></tr>
   - **Each such row defines a new context** for `system` and `T`.
   - **All subsequent data rows belong to this new context until the next colspan header or end of table**.
   - **Do NOT carry over the previous table's context past a new colspan header**.

4. **Never assign a data cell to a field based on numeric plausibility** (e.g., do NOT assume "293.15" is temperature just because it looks like one). Assignment must be based on column header semantics or explicit context from captions or colspan headers.

5. **Do not use positional alignment** between current HTML columns and header fields. Match by meaning.

6. **The `prev_extracted_rows` provides initial context ONLY for rows that appear BEFORE any colspan header in the current HTML**.

7. **Every output row must have exactly $len_header elements**. Count them.

8. **Output ONLY a valid JSON array of arrays** — nothing else.

Now generate the result.
''')