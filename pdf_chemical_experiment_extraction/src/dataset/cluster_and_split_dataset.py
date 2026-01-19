import os
import json
from collections import defaultdict


def extract_columns(data, cols):
    return [[row[i] for i in cols] for row in data]


def extract_column_except_columns(data, cols):
    return [[row[i] for i in range(len(row)) if i not in cols] for row in data]


def cluster_by_columns(data, col_indices):
    """
    根据指定的多个列的组合值对二维数组进行聚类。

    参数:
        data (list of list): 二维数组，每一行是一个列表。
        col_indices (list of int): 需要用于聚类的列索引列表。

    返回:
        list of list of list: 三维数组，每个子列表包含在指定列上具有相同值组合的所有行。
    """
    clusters = defaultdict(list)

    for row in data:
        # 提取用于聚类的键：将指定列的值组成一个元组（可哈希）
        key = tuple(row[i] for i in col_indices)
        clusters[key].append(row)

    # 返回所有聚类组（顺序不保证；如需排序可进一步处理）
    return list(clusters.values())


def cluster_and_split_dataset(
    merged_filled_tables,
    raw_datasets,
    table_with_related_segments
):
    total_dataset_count = 0

    # ============================================================
    # Step 0. 清洗表头：移除 lit header 及对应数据列
    # ============================================================
    for merged_table in merged_filled_tables.get("merged_tables", []):
        cleaned_headers = []
        kept_column_indices = []

        for col_idx, header in enumerate(merged_table.get("table_header", [])):
            header_name_lower = header.get("name", "").lower()
            if not (
                header.get("source") == "lit"
                or "lit" in header_name_lower
            ):
                cleaned_headers.append(header)
                kept_column_indices.append(col_idx)

        merged_table["table_header"] = cleaned_headers
        merged_table["table_data"] = extract_columns(
            merged_table.get("table_data", []),
            kept_column_indices
        )

    # ============================================================
    # Step 1. 构建跨文件映射
    # ============================================================
    dataset_second_step_data = {
        "pdf_file": merged_filled_tables.get("pdf_file", ""),
        "tables": []
    }

    table_id_to_segment_info = {
        str(item.get("id")): item
        for item in table_with_related_segments
        if item.get("id")
    }

    table_id_to_raw_dataset = {
        str(item.get("table_id")): item
        for item in raw_datasets
        if item.get("table_id")
    }

    # ============================================================
    # Step 2. 逐表处理
    # ============================================================
    for merged_table in merged_filled_tables.get("merged_tables", []):
        table_id = merged_table.get("table_id")
        if not table_id:
            continue

        table_id_str = str(table_id)

        table_result = {
            "id": table_id,
            "caption": merged_table.get("table_caption", ""),
            "images": merged_table.get("images", [])
        }

        # --------------------------------------------------------
        # 2.1 相关实验段落
        # --------------------------------------------------------
        related_paragraphs = []
        segment_info = table_id_to_segment_info.get(table_id_str, {})

        tag_to_paragraph = {}
        for paragraph in segment_info.get(
            "candidate_experiment_setting_paragraphs", []
        ):
            tag = paragraph.get("tag")
            content = paragraph.get("content")
            if tag and content:
                tag_to_paragraph[tag] = content

        for tag in segment_info.get(
            "identified_experiment_setting_paragraph_tags", []
        ):
            if tag in tag_to_paragraph:
                related_paragraphs.append(tag_to_paragraph[tag])

        table_result["related_experiment_setting_paragraphs"] = (
            related_paragraphs
        )

        # --------------------------------------------------------
        # 2.2 header 名称 ↔ 数据列 index 映射
        # --------------------------------------------------------
        header_name_to_col_index = {}
        header_name_to_header_item = {}

        for col_idx, header in enumerate(merged_table.get("table_header", [])):
            header_name = header.get("name")
            if header_name:
                header_name_to_col_index[header_name] = col_idx
                header_name_to_header_item[header_name] = header

        # --------------------------------------------------------
        # 2.3 dataset 拆分配置
        # --------------------------------------------------------
        dataset_split_info = table_id_to_raw_dataset.get(
            table_id_str, {}
        ).get("enhanced_dataset_extracted", {})

        global_variables = dataset_split_info.get("global_variable", [])
        constraints = dataset_split_info.get("constraint", [])
        dataset_definitions = dataset_split_info.get("dataset", [])

        global_variable_names = [
            gv.get("name")
            for gv in global_variables
            if gv.get("name")
        ]

        # 补全 global_variable 的 header 信息
        for gv in global_variables:
            gv_name = gv.get("name")
            if gv_name in header_name_to_header_item:
                for key, value in header_name_to_header_item[gv_name].items():
                    gv.setdefault(key, value)

        # ========================================================
        # Step 3. 逐 dataset 处理
        # ========================================================
        datasets_for_table = []

        for dataset_def in dataset_definitions:
            variable_list = []

            # ---------- variables ----------
            for var in dataset_def.get("variable", []):
                var_name = var.get("name")
                if not var_name or var_name in global_variable_names:
                    continue

                var_info = var.copy()
                if var_name in header_name_to_header_item:
                    for key, value in header_name_to_header_item[var_name].items():
                        var_info.setdefault(key, value)

                variable_list.append(var_info)

            # ---------- experimental property ----------
            expt_property = dataset_def.get(
                "expt_property", {}
            ).copy()
            property_name = expt_property.get("name")

            if property_name in header_name_to_header_item:
                for key, value in header_name_to_header_item[property_name].items():
                    expt_property.setdefault(key, value)

            # ====================================================
            # Step 4. 抽取所需数据列
            # ====================================================
            table_data = merged_table.get("table_data", [])

            selected_column_indices = []
            extracted_name_to_new_index = {}
            next_new_index = 0

            for gv in global_variables:
                name = gv.get("name")
                if name in header_name_to_col_index:
                    selected_column_indices.append(
                        header_name_to_col_index[name]
                    )
                    extracted_name_to_new_index[name] = next_new_index
                    next_new_index += 1

            for var in variable_list:
                name = var.get("name")
                if name in header_name_to_col_index:
                    selected_column_indices.append(
                        header_name_to_col_index[name]
                    )
                    extracted_name_to_new_index[name] = next_new_index
                    next_new_index += 1

            if property_name in header_name_to_col_index:
                selected_column_indices.append(
                    header_name_to_col_index[property_name]
                )
                extracted_name_to_new_index[property_name] = next_new_index

            extracted_data = extract_columns(
                table_data,
                selected_column_indices
            )

            # ====================================================
            # Step 5. 按 global_variable 拆分
            # ====================================================
            if not global_variables:
                datasets_for_table.append({
                    "global_variable": [],
                    "variable": variable_list,
                    "expt_property": expt_property,
                    "data": extracted_data
                })
                total_dataset_count += 1
            else:
                gv_column_indices = [
                    extracted_name_to_new_index[gv["name"]]
                    for gv in global_variables
                    if gv.get("name") in extracted_name_to_new_index
                ]

                clustered_data = cluster_by_columns(
                    extracted_data,
                    gv_column_indices
                )

                for cluster in clustered_data:
                    for gv in global_variables:
                        name = gv.get("name")
                        if name in extracted_name_to_new_index:
                            gv["value"] = cluster[0][
                                extracted_name_to_new_index[name]
                            ]

                    cleaned_cluster = extract_column_except_columns(
                        cluster,
                        gv_column_indices
                    )

                    datasets_for_table.append({
                        "global_variable": global_variables,
                        "constraint": constraints,
                        "variable": variable_list,
                        "expt_property": expt_property,
                        "data": cleaned_cluster
                    })
                    total_dataset_count += 1

        table_result["dataset"] = datasets_for_table
        dataset_second_step_data["tables"].append(table_result)

    print(
        f"Total datasets after second step enhancement: "
        f"{total_dataset_count}"
    )
    return dataset_second_step_data
