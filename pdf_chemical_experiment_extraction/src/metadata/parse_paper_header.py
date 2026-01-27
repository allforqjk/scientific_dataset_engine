import json
from string import Template
from src.utils.pathUtils import get_mineru_result_paths
from src.llm.Qwen3Client import QwenClient
from src.llm.ParateraQwenClient import ParateraQwenClient
from src.utils.formatUtils import safe_json_loads

# 解析论文头部信息，返回包含doi, pubName, pubDate, pubVolume, pubPage的字典
# 输出格式如下：
# {
#   "doi": "",
#   "pubName": "",
#   "pubDate": "",
#   "pubVolume": "",
#   "pubPage": ""
# }


def parse_paper_header(pdf_name: str) -> dict:
    header_content = extract_header_text_from_mineru(pdf_name)
    user_prompt_filled = user_prompt.substitute(
        prepare_header_data=header_content)
    client = ParateraQwenClient()
    header_content = client.simple_chat(
        system_prompt=system_prompt,
        user_message=user_prompt_filled
    )
    try:
        header_dict = safe_json_loads(header_content)
        return header_dict
    except Exception as e:
        return {"error": "Failed to parse JSON from the response whilt extracting paper header.", "exception": str(e)}

# 从mineru的结果中解析出文字标签为header的内容


def extract_header_text_from_mineru(pdf_name: str) -> dict:
    mineru_result_paths = get_mineru_result_paths(pdf_name)
    header_content_list = []
    model_data_path = mineru_result_paths["model_data_path"]
    if model_data_path.exists():
        with open(model_data_path, 'r', encoding='utf-8') as f:
            model_data = json.load(f)
        for page_item in model_data:
            for block_item in page_item:
                if block_item["type"] == "header":
                    header_content_list.append(block_item["content"])

    duplicate_removed_list = list(dict.fromkeys(header_content_list))
    header_content = "\n\n".join(duplicate_removed_list)
    return header_content


system_prompt = '''
You are an expert bibliographic data extractor. When given header, footer, or other bibliographic information from a scholarly document, extract only the following fields if they appear explicitly in the input: the DOI (Digital Object Identifier) of the document, the name of the journal or conference where it was published, the publication date, the volume number, and the page range. Preserve all extracted text exactly as it appears—do not paraphrase, reformat, or normalize. If a field is not present in the input, leave its value as an empty string. Return your response strictly in the following JSON format with no additional text or explanation: {\"doi\": \"\", \"pubName\": \"\", \"pubDate\": \"\", \"pubVolume\": \"\", \"pubPage\": \"\"}
'''

user_prompt = Template(
    "Here is the bibliographic excerpt from a scholarly document: $prepare_header_data"
)
