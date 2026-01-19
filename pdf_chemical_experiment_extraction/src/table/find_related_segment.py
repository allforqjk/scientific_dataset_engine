import os
import json
from string import Template
from src.llm.Qwen3Client import QwenClient
import re
from typing import List, Dict, Any
from src.utils.pathUtils import get_mineru_result_paths


# =========================
# 🔥 High-level pipeline
# =========================
def find_related_segment(
    pdf_file: str,
    merged_table_data: Dict[str, Any]
) -> List[Dict[str, Any]]:
    
    text_with_tags = extract_text_data(pdf_file)
    table_references = extract_table_reference_words(merged_table_data)
    table_references = find_paragraphs_with_table_references(
        text_with_tags, table_references
    )
    find_experiment_setting_paragraphs(
        table_references, text_with_tags
    )
    table_references = identify_experiment_setting_paragraphs(
        table_references, merged_table_data
    )
    return table_references



# =========================
# Text extraction
# =========================
def extract_text_data(pdf_file: str) -> List[List[Dict[str, str]]]:
    """
    Extract text blocks from MinerU VLM output and assign hierarchical tags.
    """
    mineru_result_paths = get_mineru_result_paths(pdf_file)
    model_data_path = mineru_result_paths["model_data_path"]
    segments = []
    current_segment = []
    first_tag = 1
    second_tag = 1
    if not os.path.exists(model_data_path):
        return segments
    with open(model_data_path, 'r', encoding='utf-8') as f:
        model_data = json.load(f)
    for page in model_data:
        for block in page:
            if block["type"] == "text":
                current_segment.append({
                    "tag": f"{first_tag}-{second_tag}",
                    "content": block["content"]
                })
                second_tag += 1
            elif block["type"] == "title":
                if current_segment:
                    segments.append(current_segment)
                first_tag += 1
                second_tag = 1
                current_segment = []
    if current_segment:
        segments.append(current_segment)
    return segments

# =========================
# Table reference extraction
# =========================

def extract_table_reference_words(merged_table_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Use LLM to extract table reference words (e.g., Table 1, Table S2) from captions.
    """
    caption_entries = []
    for table in merged_table_data.get("merged_tables", []):
        table_id = table.get("table_id", "")
        caption = table.get("table_caption", "")
        if caption:
            caption_entries.append(f"ID: {table_id}\nCaption: {caption}")
    if not caption_entries:
        return []
    client = QwenClient()
    prompt = user_prompt_for_caption_extraction.substitute(
        entries="\n".join(caption_entries)
    )
    response = client.simple_chat(
        system_prompt=system_prompt_for_caption_extraction,
        user_message=prompt
    )
    return json.loads(response)

# =========================
# Paragraph matching
# =========================
# 原始版本V1：简单字符串匹配
# def is_table_ref_in_text(ref_word: str, text: str) -> bool:
#     escaped = re.escape(ref_word.strip())
#     pattern = r'(?<!\w)' + escaped + r'(?!\w)'
#     return bool(re.search(pattern, text))

# 修正版本V2:
TABLE_PREFIX_PATTERN = r'(?:Table|Tables|Tab\.|Tbl\.)'

TABLE_REF_IN_TEXT_PATTERN = re.compile(
    rf'\b{TABLE_PREFIX_PATTERN}\s+'
    r'([A-Z]?\d+|[IVXLCDM]+)'
    r'(?:\s*[–\-]\s*([A-Z]?\d+|[IVXLCDM]+))?',
    re.IGNORECASE
)

ROMAN_MAP = {
    'I': 1, 'V': 5, 'X': 10,
    'L': 50, 'C': 100, 'D': 500, 'M': 1000
}

def roman_to_int(s: str) -> int:
    s = s.upper()
    total = 0
    prev = 0
    for c in reversed(s):
        v = ROMAN_MAP[c]
        if v < prev:
            total -= v
        else:
            total += v
            prev = v
    return total

def is_table_ref_in_text(ref_word: str, text: str) -> bool:
    """
    Determine whether `text` references the table indicated by `ref_word`,
    allowing for plural forms and ranges like 'Tables 2–4'.
    """

    # Step 1: parse target table index from ref_word
    m = re.search(r'([A-Z]?\d+|[IVXLCDM]+)$', ref_word.strip())
    if not m:
        return False

    raw = m.group(1)

    def parse(x):
        if x.isdigit():
            return int(x)
        if re.fullmatch(r'[IVXLCDM]+', x):
            return roman_to_int(x)
        return x  # S1 / A1

    target = parse(raw)

    # Step 2: scan all table-like references in text
    for m in TABLE_REF_IN_TEXT_PATTERN.finditer(text):
        start, end = m.group(1), m.group(2)
        start_v = parse(start)

        # Case 1: single reference
        if end is None:
            if start_v == target:
                return True

        # Case 2: range reference
        else:
            end_v = parse(end)
            if isinstance(start_v, int) and isinstance(end_v, int):
                if isinstance(target, int) and start_v <= target <= end_v:
                    return True

    return False



def find_paragraphs_with_table_references(
    text_with_tags: List[List[Dict[str, str]]],
    table_references: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:

    for ref in table_references:
        ref["found_in_paragraphs"] = []

    for segment in text_with_tags:
        for para in segment:
            for ref in table_references:
                for ref_word in ref.get("reference", []):
                    if is_table_ref_in_text(ref_word, para["content"]):
                        ref["found_in_paragraphs"].append(para["tag"])

    return table_references

# =========================
# Candidate paragraph window
# =========================
def find_experiment_setting_paragraphs(
    table_references: List[Dict[str, Any]],
    text_with_tags: List[List[Dict[str, str]]],
    window_before: int = 5,
    window_after: int = 2
) -> None:

    flat = [p for seg in text_with_tags for p in seg]
    tag_to_index = {p["tag"]: i for i, p in enumerate(flat)}

    for ref in table_references:
        candidate_tags = set()
        found_tags = ref.get("found_in_paragraphs", [])
        
        # TODO:可选优化：只使用首次引用（更聚焦）
        if found_tags:
            found_tags = [found_tags[0]]
        for tag in found_tags:
            if tag not in tag_to_index:
                continue

            idx = tag_to_index[tag]
            start = max(0, idx - window_before)
            end = min(len(flat), idx + window_after + 1)

            for i in range(start, end):
                candidate_tags.add(flat[i]["tag"])

        ref["candidate_experiment_setting_paragraphs"] = [
            p for p in flat if p["tag"] in candidate_tags
        ]
        
    # TODO：后处理，某些table可能没有出现在原文中，定位不到
        
# =========================
# LLM identification
# =========================

def identify_experiment_setting_paragraphs(
    table_references: List[Dict[str, Any]],
    merged_table_data: Dict[str, Any]
) -> List[Dict[str, Any]]:
    client = QwenClient()
    table_map = {
        str(t["table_id"]): t
        for t in merged_table_data.get("merged_tables", [])
    }
    for ref in table_references:
        table_id = str(ref.get("id", ""))
        table = table_map.get(table_id)
        if not table:
            continue

        paragraphs_text = ""
        for p in ref.get("candidate_experiment_setting_paragraphs", []):
            paragraphs_text += f'Tag: {p["tag"]}\nContent: {p["content"]}\n\n'

        prompt = user_prompt_for_identify_experiment_setting.substitute(
            caption=table.get("table_caption", ""),
            header=json.dumps(table.get("table_header", []), ensure_ascii=False),
            data_preview=json.dumps(table.get("table_data", [])[:2], ensure_ascii=False),
            paragraphs=paragraphs_text
        )
        response = client.simple_chat(
            system_prompt=system_prompt_for_identify_experiment_setting,
            user_message=prompt
        )
        result = json.loads(response)
        ref["identified_experiment_setting_paragraph_tags"] = result.get("relevant_tags", [])
    return table_references



# =========================
# Prompt definitions
# =========================

system_prompt_for_caption_extraction = '''
You are a precise data extraction tool. Your task is to extract table identifiers (e.g., "Table 1", "Table 2") from academic table captions. 
Always output valid JSON in the exact format requested—no explanations, no extra text.
'''

user_prompt_for_caption_extraction = Template('''
Extract table identifiers from the following list of {id: caption} entries.

For each entry:
- Look at the caption.
- If it starts with a pattern like "Table X" (where X is a number or alphanumeric label), extract that full phrase (e.g., "Table 1", "Table S3").
- Place the extracted phrase in a list under the key "reference".
- If no such pattern is found, use an empty list: "reference": [].

Return a JSON array of objects in this exact format:
[
  {
    "id": "original_id",
    "reference": ["Table X"]
  }
]

Input entries:
$entries

Output (JSON only, no markdown, no commentary):
''')

system_prompt_for_identify_experiment_setting = '''
You are an expert academic assistant. Your task is to identify which paragraphs describe the experimental configuration, column definitions, or data context of a given table.
Return only a JSON object with a key "relevant_tags" containing a list of paragraph tags.
Do not explain, do not output anything else.
'''

user_prompt_for_identify_experiment_setting = Template('''
You are given:
1. A table demo consisting of:
   - Caption: $caption
   - Header: $header
   - First two rows of data: $data_preview

2. A list of paragraphs, each with a unique "tag" and "content".

Your task:
Identify which paragraphs provide information that is NECESSARY to understand or reproduce the data in this table.

Specifically, select paragraphs that describe ONE OR BOTH of the following:

A. Experimental configuration and data generation
- Experimental materials, sample sources, purity, and preparation,
- Measurement instruments, calibration procedures, and operating conditions,
- Experimental parameters (e.g., temperature, composition range, repetitions),
- Measurement accuracy, precision, uncertainty, and data averaging.

B. Definitions of table columns
- Explicit definitions or meanings of the quantities listed in the table header,
- Units or physical interpretations of the table columns.

IMPORTANT EXCLUSIONS:
Do NOT select paragraphs that:
- Provide mathematical derivations or detailed calculation formulas,
- Analyze or interpret the observed data,
- Only state that results are shown in the table.

Return ONLY the tags of the selected paragraphs.

Input paragraphs:
$paragraphs

Output format:
{
  "relevant_tags": ["tag1", "tag2"]
}
''')
