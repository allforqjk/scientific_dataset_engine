import os
from scripts.run_pipeline import run_pipeline
from config.paths import RAW_PDF_DIR


def main() -> None:
    pdf_files = [
        f for f in os.listdir(RAW_PDF_DIR) if f.lower().endswith(".pdf")
    ]
    flag = True
    for pdf_file in pdf_files:
        # if pdf_file == "10.1007_s10765-010-0737-5.pdf":
        #     flag = False
        # if flag:
        #     continue
        run_pipeline(pdf_file)
        print(f"Completed processing for {pdf_file}")


if __name__ == "__main__":
    main()
