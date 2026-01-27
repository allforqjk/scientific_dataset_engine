import json
from string import Template
from src.utils.pathUtils import get_mineru_result_paths
from src.llm.Qwen3Client import QwenClient
from src.llm.ParateraQwenClient import ParateraQwenClient
from src.utils.formatUtils import safe_json_loads

# 解析论文标题，返回包含title
# 输出格式如下：
# {
#   "title": "论文标题"
# }


def parse_paper_title(pdf_name: str) -> dict:
    title_content = extract_title_text_from_mineru(pdf_name)
    user_prompt_filled = user_prompt.substitute(text=title_content)
    client = ParateraQwenClient()
    title_content = client.simple_chat(
        system_prompt=system_prompt,
        user_message=user_prompt_filled
    )
    try:
        title_dict = safe_json_loads(title_content)
        return title_dict
    except Exception as e:
        return {"error": "Failed to parse JSON from the response whilt extracting paper title.", "exception": str(e)}


def extract_title_text_from_mineru(pdf_name: str) -> dict:
    mineru_result_paths = get_mineru_result_paths(pdf_name)
    title_content_list = []
    model_data_path = mineru_result_paths["model_data_path"]
    if model_data_path.exists():
        with open(model_data_path, 'r', encoding='utf-8') as f:
            model_data = json.load(f)
        for page_item in model_data:
            for block_item in page_item:
                if block_item["type"] == "title":
                    title_content_list.append(block_item["content"])

    duplicate_removed_list = list(dict.fromkeys(title_content_list))
    title_content = "\n\n".join(duplicate_removed_list)
    return title_content


system_prompt = '''You will be given text that contains the title and/or subtitle information of an academic paper. Your task is to identify and extract the main title of the paper. Ignore subtitles, section headers, footnotes, or any non-title text. If multiple candidate titles appear, select the most complete and representative main paper title. Do not add, remove, or modify any wording—preserve the title exactly as it appears in the input. Return your response strictly in the following JSON format with no additional text or explanation: {"title": ""}
'''

user_prompt = Template(
    'Input text: $text'
)
