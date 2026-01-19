
import json
import os
from string import Template

import concurrent.futures
from src.utils.simpleUtils import image_to_data_url
from src.utils.pathUtils import get_file_paths, get_mineru_result_paths
from openai import OpenAI
from typing import List, Dict, Any
from src.llm.Qwen3Client import QwenClient
from src.utils.formatUtils import safe_json_loads


def parse_table(pdf_name: str) -> dict:
    merged_table_list = extract_and_merge_tables(pdf_name)
    parse_tables_with_vlm(pdf_name, merged_table_list)
    return {
        "pdf_file": pdf_name,
        "merged_tables": merged_table_list,
    }


# =========================================================
# Table Extraction & Merge Logic
# =========================================================

def extract_and_merge_tables(pdf_name: str) -> List[Dict[str, Any]]:
    mineru_paths_obj = get_mineru_result_paths(pdf_name)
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

        for tid in group["table_id"]:
            table_data = table_lookup.get(tid)
            if table_data:
                merged_contents.append({
                    "img_path": table_data["img_path"],
                    "mineru_content": table_data["table_content"],
                })

        merged_tables.append({
            "table_id": new_table_id,
            "table_caption": group["table_caption"],
            "table_content": merged_contents,
        })

        new_table_id += 1

    return merged_tables


# =========================================================
# VLM Parsing Logic
# =========================================================

def parse_single_image_with_vlm(image_path: str) -> str:
    """
    Parse a single table image using Qwen-VL.
    """
    client = OpenAI(
        api_key=os.getenv("QWEN_DASHSCOPE_API_KEY"),
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    )

    image_data_url = image_to_data_url(image_path)

    completion = client.chat.completions.create(
        model="qwen-vl-max",
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_data_url}},
                    {"type": "text", "text": prompt_for_qwen3_vl_table_parse.substitute()},
                ],
            }
        ],
        max_tokens=6000,
    )

    return completion.choices[0].message.content


def parse_tables_with_vlm(
    pdf_name: str,
    merged_tables: List[Dict[str, Any]],
):
    """
    Concurrently parse all table images with Qwen-VL.
    """
    mineru_paths_obj = get_mineru_result_paths(pdf_name)
    image_root = mineru_paths_obj["images_dir"]
    image_root_str = str(image_root)
    parse_tasks = []
    for table in merged_tables:
        table_id = table["table_id"]
        for idx, content in enumerate(table["table_content"]):
            img_rel_path = content["img_path"]
            # 这里处理一下路径，确保是正确的：可能image_root结尾是images，然后img_rel_path开头也是images,需要去掉一个
            if img_rel_path.startswith("images/"):
                img_rel_path = img_rel_path[len("images/"):]
            img_full_path = os.path.join(image_root_str, img_rel_path)

            if not os.path.exists(img_full_path):
                print(f"Warning: Image not found - {img_full_path}")
                continue
            parse_tasks.append({
                "image_path": img_full_path,
                "content_ref": content,
                "table_id": table_id,
                "index": idx,
            })

    if not parse_tasks:
        print("No valid images found for VLM parsing.")
        return

    print(f"Starting concurrent VLM parsing for {len(parse_tasks)} images...")

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        future_map = {
            executor.submit(parse_single_image_with_vlm, task["image_path"]): task
            for task in parse_tasks
        }

        for future in concurrent.futures.as_completed(future_map):
            task = future_map[future]
            try:
                result = future.result()
                task["content_ref"]["qwen3_vlm_content"] = result
            except Exception as e:
                print(
                    f"Failed to parse image {task['image_path']}: {e}"
                )

    print("Completed VLM parsing.")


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


# 对表格图片进行解析成html
prompt_for_qwen3_vl_table_parse = Template('''
Identify table data and return it in HTML format.                                           
''')


def load_image_rotation_map(pdf_path: str, output_root: str) -> Dict[str, int]:
    """
    Load image rotation metadata from MinerU middle JSON.
    """
    pdf_stem = os.path.splitext(os.path.basename(pdf_path))[0]
    middle_json_path = os.path.join(
        output_root, pdf_stem, "vlm", f"{pdf_stem}_middle.json"
    )

    if not os.path.exists(middle_json_path):
        return {}

    with open(middle_json_path, "r", encoding="utf-8") as f:
        middle_data = json.load(f)

    rotation_map: Dict[str, int] = {}

    for page in middle_data.get("pdf_info", []):
        for para in page.get("para_blocks", []):
            if para.get("type") != "table":
                continue

            for block in para.get("blocks", []):
                if block.get("type") != "table_body":
                    continue

                angle = block.get("angle", 0)

                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        image_path = span.get("image_path")
                        if image_path:
                            rotation_map[image_path] = angle

    return rotation_map
