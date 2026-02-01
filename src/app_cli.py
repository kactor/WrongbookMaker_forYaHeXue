import argparse
from wrongbook.core import build_wrongbook_zip

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--excel", required=True)
    ap.add_argument("--test_pdf", required=True)
    ap.add_argument("--hw_pdf", default="")
    ap.add_argument("--cover_pdf", required=True)
    ap.add_argument("--lecture_map", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--fontfile", default="")
    ap.add_argument("--skip_empty", action="store_true")
    args = ap.parse_args()

    build_wrongbook_zip(
        excel_path=args.excel,
        test_pdf_path=args.test_pdf,
        hw_pdf_path=args.hw_pdf or None,
        cover_pdf_path=args.cover_pdf,
        lecture_map_path=args.lecture_map,
        out_dir=args.out_dir,
        skip_empty=args.skip_empty,
        fontfile=args.fontfile or None,
        log_cb=print,
        progress_cb=lambda done, total, name: None,
    )

if __name__ == "__main__":
    main()
