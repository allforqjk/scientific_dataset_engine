from pathlib import Path
from typing import Dict
from config.paths import RAW_PDF_DIR, MIDDLE_DATA_DIR, FINAL_DATASET_DIR
import json


def get_file_paths(pdf_name: str) -> Dict[str, Path]:
    """
    根据 PDF 文件名，生成 pipeline 中各阶段所需的路径。

    Args:
        pdf_name (str): PDF 文件名（如 "paper.pdf"）

    Returns:
        Dict[str, Path]: 包含以下键的字典：
            - 'name_without_ext': 文件名（不含扩展名）
            - 'raw_pdf_path': 原始 PDF 完整路径
            - 'middle_data_dir': 中间数据目录
            - 'final_dataset_dir': 最终数据集目录
            - 'mineru_result_dir': MinerU 输出结果目录
    """
    pdf_path = Path(pdf_name)
    name_without_ext = pdf_path.stem

    # 假设 RAW_PDF_DIR, MIDDLE_DATA_DIR 等在 config.paths 中已定义为 Path 对象
    raw_pdf_path = RAW_PDF_DIR / pdf_name
    middle_data_dir = MIDDLE_DATA_DIR / name_without_ext
    final_dataset_dir = FINAL_DATASET_DIR / name_without_ext
    mineru_result_dir = middle_data_dir / name_without_ext / "vlm"  # 避免重复拼接

    return {
        "name_without_ext": name_without_ext,
        "raw_pdf_path": raw_pdf_path,
        "middle_data_dir": middle_data_dir,
        "final_dataset_dir": final_dataset_dir,
        "mineru_result_dir": mineru_result_dir,
    }

# 获取mineru解析后的结果路径


def get_mineru_result_paths(pdf_name: str) -> Dict[str, Path]:
    paths = get_file_paths(pdf_name)
    mineru_result_dir = paths["mineru_result_dir"]
    name_without_ext = paths["name_without_ext"]
    images_dir = mineru_result_dir / "images"
    content_data_path = mineru_result_dir / \
        f"{name_without_ext}_content_list.json"
    middle_data_path = mineru_result_dir / f"{name_without_ext}_middle.json"
    model_data_path = mineru_result_dir / f"{name_without_ext}_model.json"
    markdown_data_path = mineru_result_dir / f"{name_without_ext}.md"
    return {
        "images_dir": images_dir,
        "content_data_path": content_data_path,
        "middle_data_path": middle_data_path,
        "model_data_path": model_data_path,
        "markdown_data_path": markdown_data_path,
    }


# 存储结果用于调试
def store_data_to_debug(file_name: str, data: dict, debug_name: str):
    paths_obj = get_file_paths(file_name)
    data_path = paths_obj["middle_data_dir"] / f"debug_{debug_name}.json"
    json.dump(data, open(data_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=4)
    
# 获取储存的调试结果的内容
def get_debug_data(file_name: str, debug_name: str) -> dict:
    paths_obj = get_file_paths(file_name)
    data_path = paths_obj["middle_data_dir"] / f"debug_{debug_name}.json"
    if data_path.exists():
        return json.load(open(data_path, "r", encoding="utf-8"))
    else:
        return {}
