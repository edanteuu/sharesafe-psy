"""Run the full pipeline on every example; save redacted PNG + verbatim run JSON."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PIL import Image

from sharesafe.client import VisionPsyClient
from sharesafe.pipeline import run_pipeline

ROOT = os.path.join(os.path.dirname(__file__), "..")


def main():
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "examples", "ground_truth.json")) as fh:
        truth = json.load(fh)
    client = VisionPsyClient()
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for entry in truth:
        if only and only not in entry["file"]:
            continue
        stem = os.path.splitext(entry["file"])[0]
        img = Image.open(os.path.join(ROOT, "examples", entry["file"]))
        result = run_pipeline(img, client)
        result["redacted"].save(os.path.join(ROOT, "results", stem + "_redacted.png"))
        report = {
            "file": entry["file"], "status": result["status"],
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
        with open(os.path.join(ROOT, "results", stem + "_run.json"), "w") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
        print(entry["file"], result["status"], f"{result['total_elapsed_s']}s",
              f"findings={len(result['findings'])}")


if __name__ == "__main__":
    main()
