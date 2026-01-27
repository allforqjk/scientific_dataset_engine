import os
from scripts.run_pipeline import run_pipeline
from config.paths import RAW_PDF_DIR, DATA_DIR
import json


def main() -> None:
    pdf_files = [
        f for f in os.listdir(RAW_PDF_DIR) if f.lower().endswith(".pdf")
    ]
    flag = True
    tables_list = []
    num = 0
    for pdf_file in pdf_files:
        # if pdf_file == "10.1007_s10765-010-0737-5.pdf":
        #     flag = False
        # if flag:
        #     continue
        # num += 1
        # if num <=6:
        #     continue
        # if num > 6:
        #     break

        result = run_pipeline(pdf_file)

    # Save the tables_list to a JSON file for further analysis
    # with open(os.path.join(DATA_DIR, "debug_table_format.json"), "w", encoding="utf-8") as f:
    #     json.dump(tables_list, f, ensure_ascii=False, indent=4)


if __name__ == "__main__":
    main()
