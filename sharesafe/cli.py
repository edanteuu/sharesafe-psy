"""CLI: python -m sharesafe.cli INPUT.png -o OUTPUT.png --report report.json"""
import argparse
import json
import sys

from PIL import Image

from .client import VisionPsyClient
from .pipeline import run_pipeline


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sharesafe")
    ap.add_argument("input")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--report")
    ap.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    ap.add_argument("--model", default="VisionPsy2-850M")
    ap.add_argument("--no-ocr", action="store_true",
                    help="skip RapidOCR locator; use model bboxes only")
    args = ap.parse_args(argv)

    img = Image.open(args.input)
    client = VisionPsyClient(args.base_url, args.model)
    result = run_pipeline(img, client, use_ocr=not args.no_ocr)
    result["redacted"].save(args.output, format="PNG")  # fresh RGB, no EXIF
    report = {
        "input": args.input, "output": args.output, "status": result["status"],
        "findings": [f.to_dict() for f in result["findings"]],
        "public_keep": result["public_keep"],
        "detect_raw": result["detect_raw"],
        "detect_elapsed_s": result["detect_elapsed_s"],
        "verify_raw": result["verify_raw"],
        "verify_elapsed_s": result["verify_elapsed_s"],
        "remaining": [f.to_dict() for f in result["remaining"]],
        "ocr_lines": result["ocr_lines"],
        "rounds": result["rounds"],
        "total_elapsed_s": result["total_elapsed_s"],
    }
    if args.report:
        with open(args.report, "w") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
    print(json.dumps({k: report[k] for k in
                      ("status", "total_elapsed_s")}, indent=2))
    for f in result["findings"]:
        print(f"- [{f.source}] {f.type}: {f.exact_text!r} bbox={f.bbox} via {f.located_by}")
    return 0 if result["status"] == "SAFE_TO_SHARE" else 2


if __name__ == "__main__":
    sys.exit(main())
