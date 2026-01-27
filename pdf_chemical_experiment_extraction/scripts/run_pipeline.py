import sys
from pathlib import Path
from typing import Tuple
from src.utils.pathUtils import get_file_paths, store_data_to_debug, get_debug_data
from src.mineru.mineru_parse import using_mineru_parse_pdf
from src.metadata.parse_metadata import parse_metadata
from src.table.merge_paginated_tables import merge_paginated_tables
from src.table.find_related_segment import find_related_segment, integrate_related_segments
from src.table.analysis_table_structure import analysis_table_structure
from src.table.fill_table_data import fill_table_data
from src.table.merge_paginated_tables_data import merge_paginated_tables_data
from src.dataset.enhance_data_environment import enhance_data_environment
from src.dataset.cluster_and_extra_dataset import cluster_and_extra_dataset
from src.dataset.enhance_experience_dataset_info import enhance_experience_dataset_info


def generate_output_path(pdf_file: str | Path):
    paths_obj = get_file_paths(pdf_file)
    # 判断该文件是否存在
    if not paths_obj["raw_pdf_path"].exists():
        raise FileNotFoundError(f"File not found: {paths_obj['raw_pdf_path']}")
    # 创建middle_data_dir，final_dataset_dir
    paths_obj["middle_data_dir"].mkdir(parents=True, exist_ok=True)
    paths_obj["final_dataset_dir"].mkdir(parents=True, exist_ok=True)


def run_pipeline(pdf_file: str | Path) -> None:
    # 1. 生成输出路径
    generate_output_path(pdf_file)

    # # 2. 使用mineru对pdf进行解析
    # parse_result = using_mineru_parse_pdf(pdf_file)
    # if parse_result is not None:
    #     # 解析结果失败
    #     raise RuntimeError("PDF parsing failed." + str(parse_result))

    # 3. 对文献的元数据进行处理
    metadata = parse_metadata(pdf_file)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, metadata, "metadata")

    # 4. 对表格数据进行分页合并
    paginated_merged_tables = merge_paginated_tables(pdf_file)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, paginated_merged_tables,
                        "paginated_merged_tables")

    paginated_merged_tables = get_debug_data(
        pdf_file, "paginated_merged_tables")
    # # 5. 从表格的caption出发，获取表格相关的上下文信息
    related_segments = find_related_segment(
        pdf_file, paginated_merged_tables)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, related_segments,
                        "related_segments")
    # 将两个结果合并到一起，便于后续处理
    tables_with_related_segments = integrate_related_segments(
        paginated_merged_tables, related_segments)
    store_data_to_debug(pdf_file, tables_with_related_segments,
                        "tables_with_related_segments")

    tables_with_related_segments = get_debug_data(
        pdf_file, "tables_with_related_segments")

    # 6. 对表格进行结构化分析
    analyzed_tables = analysis_table_structure(
        tables_with_related_segments)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, analyzed_tables, "analyzed_tables")

    analyzed_tables = get_debug_data(pdf_file, "analyzed_tables")

    # 7. 对表格进行数据填充
    filled_tables = fill_table_data(analyzed_tables)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, filled_tables, "filled_tables")

    filled_tables = get_debug_data(pdf_file, "filled_tables")

    # 8. 将表格数据融合在一起，行程最终的数据集，并且剔除掉一些不需要的中间数据【影响人工审核】
    merged_tables_data = merge_paginated_tables_data(filled_tables)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, merged_tables_data, "merged_tables_data")

    merged_tables_data = get_debug_data(pdf_file, "merged_tables_data")

    # ================ table 阶段处理完成 ===================

    #  9. 从上下文和caption中抽取相关的实验条件和对表头的补充信息
    environment_enhanced_datasets = enhance_data_environment(
        merged_tables_data)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, environment_enhanced_datasets,
                        "environment_enhanced_datasets")
    
    # 10. 对数据集进行处理
    clustered_data = cluster_and_extra_dataset(
        environment_enhanced_datasets)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, clustered_data, "clustered_data")
    
    clustered_data = get_debug_data(pdf_file, "clustered_data")
    # 11. 对数据集进行再次的补充和完善
    final_datasets = enhance_experience_dataset_info(
        clustered_data)
    # 暂存结果用于调试
    store_data_to_debug(pdf_file, final_datasets, "final_datasets")

    # 输出处理结束
    print("Pipeline processing completed for:", pdf_file)
    return []


def main() -> None:
    """程序主入口"""
    print("Starting the data processing pipeline...")

    # 支持从命令行传入 PDF 路径，否则使用默认示例
    if len(sys.argv) > 1:
        pdf_file = sys.argv[1]
    else:
        # 默认示例 PDF 文件路径
        pdf_file = "10.1007_s10765-005-5566-6.pdf"
    try:
        run_pipeline(pdf_file)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
    print("Data processing pipeline completed successfully.")


# ============================ 流水线主函数 V1.0（弃用） =========================

# def run_pipeline_v1(pdf_file: str | Path) -> None:
#     """
#     主数据处理流水线入口。

#     Args:
#         pdf_path (str | Path): 待处理的 PDF 文件路径。
#     """

#     # 1. 生成输出路径
#     generate_output_path(pdf_file)

#     # 2. 使用mineru对pdf进行解析
#     parse_result = using_mineru_parse_pdf(pdf_file)
#     if parse_result is not None:
#         # 解析结果失败
#         raise RuntimeError("PDF parsing failed." + str(parse_result))

#     # 3. 对文献的元数据进行处理
#     metadata = parse_metadata(pdf_file)
#     # 暂存结果用于调试
#     store_data_to_debug(pdf_file,metadata,"metadata")

#     # 4. 对图片进行结合，将属于同一个表的图片聚合，并且调用其他工具对图片进行二次处理
#     merged_tables = parse_table(pdf_file)
#     # 暂存结果用于调试
#     store_data_to_debug(pdf_file,merged_tables,"merged_tables")
#     merged_tables = get_debug_data(pdf_file,"merged_tables")

#     # 5. 利用llm对提取后的表格数据进行二次处理，主要处理表格的结构化问题，包括表头、数据的错位问题【该步骤消耗toknes较多】
#     formatted_tables = format_table_data(merged_tables)
#     # # 暂存结果用于调试
#     store_data_to_debug(pdf_file,formatted_tables,"formatted_tables")

#     formatted_tables = get_debug_data(pdf_file,"formatted_tables")
#     # 6. 对表格进行第一步处理，提取表格表头，进行第一步的结构化

#     table_with_header = generate_table_header(formatted_tables)
#     # 暂存结果用于调试
#     store_data_to_debug(pdf_file,table_with_header,"table_with_header")
    # table_with_header = get_debug_data(pdf_file,"table_with_header")

    # 5. 对表格进行第一步处理，提取表格表头，进行第一步的结构化
    # merged_tables_with_header = generate_table_header(merged_tables)
    # # 暂存结果用于调试
    # store_data_to_debug(pdf_file,merged_tables_with_header,"merged_tables_with_header")

    # merged_tables_with_header = get_debug_data(pdf_file,"merged_tables_with_header")

    # 6. 对表格进行第二步处理，讲原始数据填充到结构化表格中
    # filled_tables = fill_table_data(merged_tables_with_header)
    # # 暂存结果用于调试
    # store_data_to_debug(pdf_file,filled_tables,"filled_tables")

    # filled_tables = get_debug_data(pdf_file,"filled_tables")

    # 7. 对表格数据进行合并，同一个表格的多个部分进行合并
    # merged_filled_tables = merge_table_parts(filled_tables)
    # # 暂存结果用于调试
    # store_data_to_debug(pdf_file,merged_filled_tables,"merged_filled_tables")

    # merged_filled_tables = get_debug_data(pdf_file, "merged_filled_tables")

    # 7. 找到该表格相关的原文片段
    # table_with_related_segments = find_related_segment(pdf_file,merged_filled_tables)
    # 暂存结果用于调试
    # store_data_to_debug(pdf_file,table_with_related_segments,"table_with_related_segments")

    # table_with_related_segments = get_debug_data(
    #     pdf_file, "table_with_related_segments")
    # 8. 进行物性的增强和数据集的拆分
    # raw_datasets = enhance_property_and_extract_dataset(merged_filled_tables,table_with_related_segments)
    # # 暂存结果用于调试
    # store_data_to_debug(pdf_file,raw_datasets,"raw_datasets")

    # raw_datasets = get_debug_data(pdf_file, "raw_datasets")
    # 9. 对数据集进行聚类和拆分
    # clustered_datasets = cluster_and_split_dataset(
    #     merged_filled_tables, raw_datasets, table_with_related_segments)
    # # 暂存结果用于调试
    # store_data_to_debug(pdf_file, clustered_datasets, "clustered_datasets")

    # clustered_datasets = get_debug_data(pdf_file, "clustered_datasets")
    # 10. 对数据集进行补充和完善
    # final_datasets = enhance_experience_for_all_datasets(
    #     clustered_datasets)
    # # 暂存结果用于调试
    # store_data_to_debug(pdf_file, final_datasets, "final_datasets")
