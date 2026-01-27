import os
import json


def merge_paginated_tables_data(filled_tables):
    merged_tables = []
    for table_part in filled_tables:
        table_id = table_part.get("table_id", "")
        table_caption = table_part.get("table_caption", "")
        table_fooltnot = table_part.get("table_footnot", [])
        related_experiment_setting_segments = table_part.get(
            "related_experiment_setting_segments", [])
        analysis_table_type = table_part.get("analysis_table_type", "")
        analysis_table_format_final = table_part.get(
            "analysis_table_format_final", [])
        table_contents = table_part.get("table_content", [])
        table_images = []
        table_mineru_content = []
        table_data_rows = []
        for table_content in table_contents:
            table_images.append(table_content.get("img_path", ""))
            table_mineru_content.append(
                table_content.get("mineru_content", ""))
            table_data_rows.extend(table_content.get("filled_data_rows", []))

        merged_table = {
            "table_id": table_id,
            "table_caption": table_caption,
            "table_footnot": table_fooltnot,
            "related_experiment_setting_segments": related_experiment_setting_segments,
            "analysis_table_type": analysis_table_type,
            "analysis_table_format_final": analysis_table_format_final,
            "table_images": table_images,
            "table_mineru_content": table_mineru_content,
            "table_data_rows": table_data_rows
        }
        merged_tables.append(merged_table)
    return merged_tables
