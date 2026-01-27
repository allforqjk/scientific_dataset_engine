import json
from string import Template
from src.utils.pathUtils import get_mineru_result_paths
from src.llm.Qwen3Client import QwenClient
from src.llm.ParateraQwenClient import ParateraQwenClient
from src.utils.formatUtils import safe_json_loads

# 从PDF中分块提取结构化元数据（摘要、作者、关键词）
# 返回结果结构如下：
# {
#   "abstract": "摘要内容",
#   "authors": ["作者1", "作者2"],
#   "keywords": ["关键词1", "关键词2"]
# }


def parse_paper_abs(pdf_name: str) -> dict:
    """
    Extract structured metadata (abstract, authors, keywords) from a PDF file by processing its text blocks in chunks.
    Uses an LLM iteratively to handle long documents.
    """
    text_blocks = extract_text_from_mineru(pdf_name)
    max_iterations = 3
    blocks_per_iteration = 5
    extracted_results = []
    target_keys = ["abstract", "authors", "keywords"]
    conversation_history = []
    iteration = 0
    client = ParateraQwenClient()
    successful_json_parsing_count = 0

    while iteration < max_iterations:
        iteration += 1
        prompt = build_extraction_prompt(
            text_blocks, blocks_per_iteration, iteration)
        if not prompt:
            print("No more text data to process.")
            break

        current_messages = [{"role": "system", "content": system_prompt}]
        if iteration > 1:
            current_messages.extend(conversation_history)
        current_messages.append({"role": "user", "content": prompt})

        response = client.chat(messages=current_messages, max_tokens=2000)

        conversation_history.append({"role": "user", "content": prompt})
        conversation_history.append({"role": "assistant", "content": response})

        try:
            response_json = safe_json_loads(response)
            extracted_results.append(response_json)
            successful_json_parsing_count += 1
        except json.JSONDecodeError:
            print(f"Failed to parse JSON response in iteration {iteration}.")
            continue

        is_complete, merged_result = is_extraction_complete(
            extracted_results, target_keys)
        if is_complete:
            print("All required keys have been extracted successfully.")
            break

    if successful_json_parsing_count == 0:
        return {"error": "Failed to parse JSON from the response."}

    _, final_result = is_extraction_complete(extracted_results, target_keys)
    return final_result


def is_extraction_complete(extracted_list, required_keys):
    """Merge partial extractions and check if all required keys are present."""
    merged = {}
    for item in extracted_list:
        for key, value in item.items():
            if key not in required_keys:
                continue
            if value in [None, "", [], {}]:
                continue
            if key not in merged:
                merged[key] = value
            else:
                if isinstance(merged[key], str) and isinstance(value, str):
                    if merged[key] != value:
                        # TODO: handle conflict
                        print(
                            f"Conflict for key '{key}': '{merged[key]}' vs '{value}'")
                elif isinstance(merged[key], list) and isinstance(value, list):
                    merged[key].extend(value)
                else:
                    # TODO: handle type conflict
                    print(
                        f"Type conflict for key '{key}': {type(merged[key])} vs {type(value)}")
    # Check completeness
    for key in required_keys:
        if key not in merged:
            return False, merged
    return True, merged

# 获取所有为text类型的文本


def extract_text_from_mineru(pdf_name: str) -> list:
    mineru_result_paths = get_mineru_result_paths(pdf_name)
    text_content_list = []
    model_data_path = mineru_result_paths["model_data_path"]
    if model_data_path.exists():
        with open(model_data_path, 'r', encoding='utf-8') as f:
            model_data = json.load(f)
        for page_item in model_data:
            for block_item in page_item:
                if block_item["type"] == "text":
                    text_content_list.append(block_item["content"])
    return text_content_list


def build_extraction_prompt(text_blocks, blocks_per_iter, iteration):
    """Construct the prompt for the current iteration based on available text blocks."""
    start_idx = (iteration - 1) * blocks_per_iter
    end_idx = start_idx + blocks_per_iter
    current_blocks = text_blocks[start_idx:end_idx]

    if not current_blocks:
        return None

    joined_text = "\n\n".join(current_blocks)
    if iteration == 1:
        return first_chat_user_prompt.substitute(text=joined_text)
    else:
        return next_chat_user_prompt.substitute(text=joined_text)


# System prompt
system_prompt = '''You are an expert data extractor. Your task is to extract specific information from the provided text data. 
Please ensure that the extracted information is accurate and formatted correctly in JSON.'''

# First chat template
first_chat_user_prompt = Template('''
You will be given the full text of an academic paper.
Your task is to extract the following information exactly as it appears in the original text, without rewriting, paraphrasing, or normalizing the content.
Fields to extract:

1. Abstract — the paper’s abstract text

2. Authors — the list of author names

3. Keywords — the list of keywords provided in the paper

Extraction rules:
- Do not modify the original wording, punctuation, capitalization, or formatting.
- If a field is not found, return an empty string ("") or empty list ([]) as appropriate.
- Do not infer or generate missing information.

Input text:
$text

Output requirements:
Return the result strictly in the following JSON format, with no additional text or explanation:

{
  "abstract": "",
  "authors": [],
  "keywords": []
}
''')

# Subsequent chat template
next_chat_user_prompt = Template('''
The previously provided paper content was incomplete.
I will now give you the remaining part of the document.

Your task is to continue extracting the required information from the new content and supplement or update the previously extracted results only if new relevant information is found.

Rules:
- Extract information strictly from the newly provided text.
- Do not repeat or modify previously extracted content unless the new text provides missing or more complete information.
- Do not infer or fabricate information that does not explicitly appear in the text.

New input text:
$text
''')
