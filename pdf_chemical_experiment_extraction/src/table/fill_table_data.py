from bs4 import BeautifulSoup
import json
import os
from string import Template
from src.llm.ParateraQwenClient import ParateraQwenClient
from src.utils.formatUtils import safe_json_loads


def fill_table_data(merged_tables_with_header) -> dict:
    client = ParateraQwenClient()
    for table_part in merged_tables_with_header:
        if table_part.get("analysis_table_type", "") not in ["experience", "experience and literature"]:
            continue
        table_id = table_part.get("table_id", "")
        table_caption = table_part.get("table_caption", "")
        table_footnote = table_part.get("table_footnote", [])
        table_footnote_text = "\n".join(table_footnote)
        table_related_segments = table_part.get(
            "related_experiment_setting_segments", [])
        related_text = ",".join(
            [seg.get("content", "") for seg in table_related_segments]
        )
        table_header = table_part.get("analysis_table_format_final", [])
        table_contents = table_part.get("table_content", [])
        prev_context_html = ""
        for table_content in table_contents:
            mineru_html_result = table_content.get("mineru_content", "")
            if not mineru_html_result:
                continue
            header_len = len(table_header)

            prompt_filled = user_prompt_for_fill_table_continuation_final.substitute(
                caption=table_caption,
                header=json.dumps(table_header, ensure_ascii=False),
                len_header=header_len,
                prev_context_html=prev_context_html,
                current_html=mineru_html_result
            )
            response = client.simple_chat(
                user_message=prompt_filled
            )
            response_json = safe_json_loads(response)
            data_rows = response_json.get("data", [])
            last_content_html = response_json.get("last_content_html", "")
            table_content['filled_data_rows'] = data_rows
            prev_context_html = last_content_html
    return merged_tables_with_header


user_prompt_for_fill_table_continuation_final = Template('''
You are a precise scientific table data filler operating with an explicit experimental context.

Inputs:
- Table caption: "$caption"
- Header (ordered field names): $header
- Header length: $len_header
- Previous active context row (HTML, may be empty):
$prev_context_html
- Current HTML table:
$current_html

Your task:
1. Extract tabular data rows from the current HTML table.
2. Fill them into a structured data frame aligned to the given header.
3. Track the most recent active context row at the END of the current HTML.

Output format (STRICT):
Return a single JSON object with exactly two keys:
{
  "data": [ [...], [...], ... ],
  "last_content_html": "<tr>...</tr>" or ""
}

Definitions:
- A **context row** is an HTML row of the form:
  <tr><td colspan="N">System description (conditions)</td></tr>
- Context rows define global experimental conditions (e.g., system, composition, temperature)
  that apply to all following data rows until a new context row appears.

Rules:

1. **Preserve all text exactly** as it appears in the HTML or caption.
   - Do NOT normalize, clean, translate, or reinterpret any value.

2. **Context handling**:
   - Initialize the active context as `Previous active context row`.
   - While scanning the current HTML top to bottom:
     - If a new context row appears, it becomes the active context.
     - All subsequent data rows inherit this active context.
   - At the end of processing, `last_content_html` MUST be:
     - The last context row encountered in the current HTML, if any;
     - Otherwise, an empty string "".

3. **Row extraction**:
   - Only extract true data rows (rows consisting of multiple data cells).
   - Skip header rows and context rows themselves.

4. **For each output data row and each header field (in order)**:
   a) If the field matches a column header in the current HTML table
      (by semantic meaning of the header text), use the corresponding cell value.
   b) Else, if the field can be inferred from the currently active context row
      (e.g., system name, component indices, temperature), use that value.
   c) Else, if the field can be inferred from the table caption, use that value.
   d) Otherwise, output an empty string ("").

5. **Semantic matching only**:
   - Do NOT rely on column position.
   - Do NOT infer meaning from numeric appearance (e.g., do NOT assume 298.15 is temperature
     unless explicitly stated in a context row or caption).

6. **Context scope rules**:
   - A previous context applies ONLY until replaced by a new context row
     appearing in the current HTML.
   - A new context row always overrides any previous context.

7. **Output shape constraints**:
   - Each row in `"data"` MUST contain exactly `$len_header` string elements.
   - The order MUST exactly match the provided header list.

8. **Output constraints**:
   - Output ONLY valid JSON.
   - No markdown, no comments, no extra text.
   - `"data"` may be an empty list if no data rows are present.
   - `"last_content_html"` may be an empty string if no context row appears.

Now generate the result.
''')


# system_prompt_for_fill_table = '''
# You are a scientific data extraction engine specialized in converting tabular data from physical chemistry literature into structured, analysis-ready JSON records.
# '''

# user_prompt_for_fill_table_first = Template('''
# You are a precise data aligner for scientific tables.

# Inputs:
# - Caption: "$caption"
# - Header: a list of $len_header field identifiers: $header
# - HTML table: $html_content

# Task: Output a JSON array where each row contains exactly $len_header string values, in the same order as the header.

# Rules:
# 1. **Preserve all text exactly** — no modification, cleaning, or interpretation.

# 2. **Use only two sources**:
#    - The HTML table's data rows (skip header/group rows)
#    - The caption (for global metadata that applies to all rows)

# 3. **For each field in the header**:
#    - If the field corresponds to a column in the HTML table (by semantic similarity of its name to the HTML column header), use the cell value from that column.
#    - If the field is not represented as a column but can be inferred globally from the caption (e.g., a temperature, pressure, or condition mentioned once), use that value for every row.
#    - If the field has no source, output an empty string ("").

# 4. **Do not assume positional correspondence** between HTML columns and header fields. Match by meaning, not index.

# 5. **Every output row must have exactly $len_header elements**. Verify the count.

# 6. **Output ONLY a valid JSON array of arrays** — no other text, no markdown.

# Now generate the result.
# ''')


# user_prompt_for_fill_table_continuation = Template('''
# You are a precise scientific table extractor that handles continued tables across pages and **multiple sub-systems within a single HTML table**.

# Inputs:
# - Current table caption: "$caption"
# - Header (field names in order): $header
# - Header length: $len_header
# - Previous table's last 4 rows (raw HTML): $prev_html_snippet
# - Previous table's last 4 extracted rows (structured): $prev_extracted_rows
# - Current table HTML to extract: $current_html

# Task: Output a JSON array where each row has exactly $len_header string values, in the exact order of the header.

# Rules:
# 1. **Preserve all text exactly** — no cleaning, conversion, or interpretation.

# 2. **Field assignment must follow this priority**:
#    a) If a field in the header matches (by name semantics) a column header in the current HTML table, use the corresponding cell value.
#    b) Else, if the field can be inferred from an **explicit sub-table header within the current HTML** (e.g., a <td colspan> row stating "X + Y (T K)"), **use the system and temperature from the most recent such sub-header above the data row**.
#    c) Else, if the field can be inferred from the overall table caption, use that value.
#    d) Else, if the field is missing in the current table but was present in the previous table, take its value from the LAST ROW of `prev_extracted_rows` and use it **only until a new sub-table header appears in the current HTML**.
#    e) Otherwise, output an empty string ("").

# 3. **Crucially: The current HTML may contain one or more sub-table sections**, each introduced by a row like:
#       <tr><td colspan="N">System Name (T K)</td></tr>
#    - **Each such row defines a new context** for `system` and `T`.
#    - **All subsequent data rows belong to this new context until the next colspan header or end of table**.
#    - **Do NOT carry over the previous table's context past a new colspan header**.

# 4. **Never assign a data cell to a field based on numeric plausibility** (e.g., do NOT assume "293.15" is temperature just because it looks like one). Assignment must be based on column header semantics or explicit context from captions or colspan headers.

# 5. **Do not use positional alignment** between current HTML columns and header fields. Match by meaning.

# 6. **The `prev_extracted_rows` provides initial context ONLY for rows that appear BEFORE any colspan header in the current HTML**.

# 7. **Every output row must have exactly $len_header elements**. Count them.

# 8. **Output ONLY a valid JSON array of arrays** — nothing else.

# Now generate the result.
# ''')
