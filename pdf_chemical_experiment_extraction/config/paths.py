from pathlib import Path

# 当前项目根目录及各数据目录路径
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_PDF_DIR = DATA_DIR / "raw_pdf"
MIDDLE_DATA_DIR = DATA_DIR / "middle_data"
FINAL_DATASET_DIR = DATA_DIR / "final_datasets"

# TOKENIZER_PATH
TOKENIZER_PATH = "/data_extend/qjk_workspace/thu_graduation_project/vllm_deploy/Qwen3-4B-Instruct-2507"

# mineru路径
