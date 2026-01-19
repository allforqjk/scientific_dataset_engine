import subprocess
from pathlib import Path
from typing import Optional
from src.utils.pathUtils import get_file_paths

# 可选：将 mineru 路径设为可配置（也可从环境变量或 config 读取）
DEFAULT_MINERU_PATH = "mineru"  # 或 "/usr/local/bin/mineru"
DEFAULT_SERVER_URL = "http://127.0.0.1:30000"


def using_mineru_parse_pdf(pdf_file, server_url: Optional[str] = None) -> str:
    """
    使用 mineru 工具解析 PDF 文件并返回解析结果。

    :param pdf_file_name: 要解析的 PDF 文件路径
    :param server_url: 可选的服务器 URL，用于指定 mineru 连接的服务器
    :return: 解析后的文本内容
    """
    mineru_path = DEFAULT_MINERU_PATH
    if server_url is None:
        server_url = DEFAULT_SERVER_URL

    paths_obj = get_file_paths(pdf_file)
    # 构造命令
    cmd = [
        mineru_path,
        "-p",  paths_obj["raw_pdf_path"],
        "-o", paths_obj["middle_data_dir"],
        "-b", "vlm-http-client",
        "-u", server_url
    ]
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            timeout=600  # 10分钟超时，防止卡死
        )
        return None
    except FileNotFoundError:
        return f"MinerU executable not found: '{mineru_path}'. Please ensure it's installed and in PATH."
    except subprocess.TimeoutExpired:
        return f"MinerU timed out after 600 seconds on {pdf_file}."
    except Exception as e:
        return f"An error occurred while running MinerU: {str(e)}"