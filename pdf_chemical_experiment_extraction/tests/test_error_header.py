import os
import json
from config.paths import DATA_DIR
from src.table.analysis_table_structure import enhance_table_format,deduplicate_table_format


if __name__ == "__main__":
    error_data_file = os.path.join(DATA_DIR, "error_header_data.json")
    with open(error_data_file, "r") as f:
        error_data = json.load(f)
    
    result = enhance_table_format(error_data)
    result = deduplicate_table_format(result)
    # 保存
    output_file = os.path.join(DATA_DIR, "error_header_analysis_result.json")
    with open(output_file, "w") as f:
        json.dump(result, f, indent=4)
    