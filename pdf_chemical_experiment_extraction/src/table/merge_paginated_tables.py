import json
import os
from string import Template
from src.utils.pathUtils import get_mineru_result_paths
from typing import List, Dict, Any
from src.llm.Qwen3Client import QwenClient
from src.utils.formatUtils import safe_json_loads
from src.utils.previewUtils import strip_code_fence, extract_first_n_trs, normalize_html_whitespace


def merge_paginated_tables(pdf_file: str):
    # 将pdf中的表格进行合并，同一个表格被拆分成多个部分的情况，合并到一个list中
    merged_tables = extract_and_merge_tables(pdf_file)

    return merged_tables


def extract_and_merge_tables(pdf_file: str) -> List[Dict[str, Any]]:
    # 将pdf中的表格进行合并，同一个表格被拆分成多个部分的情况，合并到一个list中

    mineru_paths_obj = get_mineru_result_paths(pdf_file)
    content_data_path = mineru_paths_obj["content_data_path"]
    raw_table_items: List[Dict[str, Any]] = []
    if os.path.exists(content_data_path):
        with open(content_data_path, "r", encoding="utf-8") as f:
            content_items = json.load(f)
            for item in content_items:
                if item.get("type") == "table":
                    raw_table_items.append(item)
    table_entries: List[Dict[str, Any]] = []
    last_caption = ""
    table_counter = 1

    for item in raw_table_items:
        caption_list = item.get("table_caption", [])
        table_footnote_list = item.get("table_footnote", [])

        if not caption_list or not caption_list[0].strip():
            caption_text = last_caption
        else:
            caption_text = ";".join(caption_list).strip()
            last_caption = caption_text

        table_entries.append({
            "table_id": table_counter,
            "caption": caption_text,
            "img_path": item["img_path"],
            "table_content": item["table_body"],
            "footnote": table_footnote_list,
        })

        table_counter += 1
    table_lookup = {t["table_id"]: t for t in table_entries}

    table_info_text = ""
    for t in table_entries:
        table_info_text += f'{t["table_id"]}. {t["caption"]}\n'

    user_prompt = user_prompt_for_table_merge.substitute(
        tables_info=table_info_text
    )

    llm_client = QwenClient()
    llm_response = llm_client.simple_chat(
        user_message=user_prompt,
        system_prompt=system_prompt_for_table_merge,
    )

    grouped_tables = safe_json_loads(llm_response)

    merged_tables: List[Dict[str, Any]] = []
    new_table_id = 1

    for group in grouped_tables:
        merged_contents = []
        footnote_contents = []

        for tid in group["table_id"]:
            table_data = table_lookup.get(tid)
            if table_data:
                merged_contents.append({
                    "img_path": table_data["img_path"],
                    "mineru_content": table_data["table_content"],
                })
                footnote_contents.extend(table_data.get("footnote", []))

        # 将footnote保持原有顺序并去重
        seen_footnotes = set()
        unique_footnotes = []
        for fn in footnote_contents:
            if fn not in seen_footnotes:
                seen_footnotes.add(fn)
                unique_footnotes.append(fn)

        merged_tables.append({
            "table_id": new_table_id,
            "table_caption": group["table_caption"],
            "table_content": merged_contents,
            "table_footnote": unique_footnotes,
        })

        new_table_id += 1

    return merged_tables


# ======================prompt for table merge start======================
# system prmopt for determining whether to merge tables
system_prompt_for_table_merge = '''
You are a data analysis expert. Determine whether two tables represent the same table based on their titles and subtitles, focusing on semantic meaning rather than exact wording.
'''

# user prompt for determining whether to merge tables
user_prompt_for_table_merge = Template('''
You will be given a list of tables, each with a "table_id" and a "table_caption".
Some tables were split from the same original table due to layout or pagination reasons.

Your task:
- Group together tables that belong to the same original table.
- Do NOT modify any provided table captions.
- For each group, choose the most appropriate main title (typically the first occurring caption among them).
- Preserve the original input order:
    * The groups in your output must appear in the same order as the first occurrence of any table in that group in the input.
    * Within each group, the "table_id" list must list IDs in the exact order they appeared in the input.

Return the result strictly in the following JSON format:
[
  {
    "table_caption": "Main title of the group",
    "table_id": [1, 2, 3, ...]
  },
  ...
]

Here are the tables to analyze (in order):
$tables_info
''')

# ======================prompt for table merge end======================
