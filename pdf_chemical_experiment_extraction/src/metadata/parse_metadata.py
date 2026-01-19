from src.metadata.parse_paper_title import parse_paper_title
from src.metadata.parse_paper_header import parse_paper_header
from src.metadata.parse_paper_abs import parse_paper_abs


def parse_metadata(pdf_name: str) -> dict:
    """
    Parses the metadata of a research paper PDF.

    Args:
        pdf_name (str): The name of the PDF file.

    Returns:
        dict: A dictionary containing the parsed metadata including title, authors, affiliations, and abstract.
    """
    metadata = {}
    #  1. Parse the title
    title_result = parse_paper_title(pdf_name)
    metadata = merge_dicts(metadata, title_result)
    #  2. Parse the header
    header_result = parse_paper_header(pdf_name)
    metadata = merge_dicts(metadata, header_result)
    #  3. Parse the abstract
    abs_result = parse_paper_abs(pdf_name)
    metadata = merge_dicts(metadata, abs_result)
    return metadata


# 将一个dict里面的元素填充到另一个dict里面
def merge_dicts(dict1: dict, dict2: dict) -> dict:
    merged = dict1.copy()  # Create a copy of dict1
    # 将dict2中的元素填充到dict1中，如果dict2中的value为空，包括空字符串、None、空列表、空字典等，则不进行填充
    for key, value in dict2.items():
        if value not in [None, '', [], {}]:
            merged[key] = value
    return merged
