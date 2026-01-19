import json
from string import Template
from src.llm.Qwen3Client import QwenClient
from src.utils.llmUtils import count_text_token
from src.utils.previewUtils import extract_first_n_trs, strip_code_fence, normalize_html_whitespace


def format_table_data(merged_tables):
    table_datas = merged_tables['merged_tables']
    client = QwenClient()

    for table in table_datas:
        table_contents = table['table_content']
        # 只对表格的第一块提取一些表格的预览信息
        if len(table_contents) > 0:
            prev_mineru_content = table_contents[0]['mineru_content']
            prev_qwen3_vlm_content = table_contents[0]['qwen3_vlm_content']
            prev_mineru_prev_n_strs = extract_first_n_trs(
                normalize_html_whitespace(strip_code_fence(prev_mineru_content)), 8)
            prev_qwen3_prev_n_strs = extract_first_n_trs(
                normalize_html_whitespace(strip_code_fence(prev_qwen3_vlm_content)), 8)
            user_table_format_prompt = user_prompt_for_table_format.substitute(
                fragment_a=prev_mineru_prev_n_strs,
                fragment_b=prev_qwen3_prev_n_strs
            )
            preview_response = client.simple_chat(
                system_prompt=system_prompt_for_table_format,
                user_message=user_table_format_prompt,
            )
            formatted_preview_data = normalize_html_whitespace(
                strip_code_fence(preview_response))
            table['formatted_preview'] = formatted_preview_data

        for table_content in table_contents:
            mineru_content = table_content["mineru_content"]
            qwen3_vlm_content = table_content["qwen3_vlm_content"]
            # 只对mineru的结果进行格式化
            user_table_full_format_prompt = user_prompt_for_table_full_format.substitute(
                formatted_preview_data=table['formatted_preview'],
                html_data=normalize_html_whitespace(
                    strip_code_fence(mineru_content))
            )
            full_format_response = client.simple_chat(
                system_prompt=system_prompt_for_table_full_format,
                user_message=user_table_full_format_prompt,
            )
            full_formatted_data = normalize_html_whitespace(
                strip_code_fence(full_format_response))
            table_content['full_formatted_data'] = full_formatted_data

    return merged_tables


system_prompt_for_table_format = (
    "You are an expert in HTML and data table structuring. Your task is to reconcile two imperfect, "
    "partially overlapping HTML table fragments that represent the same logical table but suffer from "
    "structural misalignment, missing headers, duplicated rows, column shifts, or inconsistent markup.\n\n"
    "Strict rules:\n"
    "- Analyze both fragments together to infer the correct column schema, header labels, and data alignment based on semantic meaning.\n"
    "- Preserve every piece of original content exactly—never alter, omit, add, or reinterpret any text, number, unit, or symbol.\n"
    "- Reconstruct one single, valid, well-formed HTML table using <table>, <thead>, <tbody>, <th>, and <td> correctly.\n"
    "- For logical sections (e.g., by category or temperature), use <tr><th colspan=\"N\">Section Title</th></tr> as a row.\n"
    "- Use <sub> and <sup> only when scientific notation is clearly and consistently indicated in the input (e.g., ρ<sub>nom</sub>, m<sup>-3</sup>).\n"
    "- Resolve column mismatches by matching semantics, not position (e.g., 'Density' ≈ 'ρ', not 'Time').\n"
    "- OUTPUT ONLY THE FINAL HTML TABLE CODE. NO PREFIX, NO SUFFIX, NO EXPLANATION, NO MARKDOWN, NO APOLOGIES—JUST RAW HTML."
)

user_prompt_for_table_format = Template(
    '''Reconcile the following two HTML table fragments, which represent the same underlying table but with structural inconsistencies (e.g., misaligned columns, missing headers, or row offsets). 
Merge them into a single, clean, semantically consistent HTML table.

Table Fragment A:
$fragment_a

Table Fragment B:
$fragment_b
'''
)


system_prompt_for_table_full_format = (
    "You are an expert in document structure reconstruction. Your task is to repair a broken or "
    "misaligned HTML table by aligning it with the correct logical table structure provided as a "
    "reference preview. The reference (formatted_preview_data) defines the expected number of columns, "
    "header names, and row organization. The input HTML (html_data) contains all the actual cell content "
    "but may suffer from issues such as: missing <tr>/<td> tags, incorrect row breaks due to pagination, "
    "column misalignment, or fragmented rows across page boundaries. "
    "Your output must be a single, valid, well-formed HTML <table> that preserves ALL content from html_data "
    "while conforming exactly to the structure implied by formatted_preview_data."
)

user_prompt_for_table_full_format = Template(
    "Repair the following malformed HTML table using the provided reference structure.\n\n"
    "Reference Table Structure (formatted_preview_data):\n$formatted_preview_data\n\n"
    "Full Raw HTML Content to Repair (html_data):\n$html_data\n\n"
    "Instructions:\n"
    "- Do NOT invent new data; use ONLY the content present in html_data.\n"
    "- Reconstruct rows and cells so they match the column count and order in formatted_preview_data.\n"
    "- Handle cases where rows are split, merged, or misaligned due to pagination.\n"
    "- Output ONLY the corrected <table>...</table> block, with no extra text, explanations, or markdown."
)
