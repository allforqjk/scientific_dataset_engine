import os
import json

def merge_table_parts(table_data):
    file_name = table_data.get("pdf_file", "")
    tables = table_data.get("merged_tables", [])
    merged_tables = []
    for table in tables:
        table_id = table.get("table_id", "")
        table_caption = table.get("table_caption", "")
        table_header = table.get("inferred_schema", [])
        images = []
        table_content = table.get("table_content", [])
        table_data = []
        for content in table_content:
            img_path = content.get("img_path", "")
            if img_path:
                images.append(img_path)
            table_data.extend(content.get("filled_table", []))
        table_dict = {
            "table_id":table_id,
            "table_caption":table_caption,
            "table_header":table_header,
            "images":images,
            "table_data":table_data
        }
        merged_tables.append(table_dict)
    result = {
        "pdf_file":file_name,
        "merged_tables":merged_tables
    }
    return result