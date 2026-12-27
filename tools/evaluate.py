"""Independent verifier: pixel-coverage check against ground truth.

A secret counts as REMOVED when >=92% of its ground-truth box is solid black
in the redacted image. A public element counts as PRESERVED when its black
ratio grows by <=25 points vs the original (the text strokes themselves are
black, so an absolute threshold would flag untouched bold text). This code shares nothing with the redaction pipeline and
the pipeline never reads ground_truth.json.
"""
import json
import os
import sys

from PIL import Image

ROOT = os.path.join(os.path.dirname(__file__), "..")


def black_ratio(img, bbox):
    x1, y1, x2, y2 = [int(v) for v in bbox]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(img.size[0], x2), min(img.size[1], y2)
    if x2 <= x1 or y2 <= y1:
        return 0.0
    crop = img.crop((x1, y1, x2, y2)).convert("L")
    px = list(crop.getdata())
    return sum(1 for v in px if v < 40) / len(px)


def evaluate(results_dir=None):
    results_dir = results_dir or os.path.join(ROOT, "results")
    with open(os.path.join(ROOT, "examples", "ground_truth.json")) as fh:
        truth = json.load(fh)
    report = []
    for entry in truth:
        stem = os.path.splitext(entry["file"])[0]
        redacted_path = os.path.join(results_dir, stem + "_redacted.png")
        run_path = os.path.join(results_dir, stem + "_run.json")
        if not os.path.exists(redacted_path):
            report.append({"file": entry["file"], "error": "no redacted output"})
            continue
        img = Image.open(redacted_path)
        orig = Image.open(os.path.join(ROOT, "examples", entry["file"]))
        secrets = [e for e in entry["elements"] if e["kind"] == "secret"]
        public = [e for e in entry["elements"] if e["kind"] == "public"]
        s_detail = [{"text": e["text"], "black_ratio": round(black_ratio(img, e["bbox_px"]), 3)}
                    for e in secrets]
        p_detail = [{"text": e["text"],
                     "black_ratio": round(black_ratio(img, e["bbox_px"]), 3),
                     "orig_black_ratio": round(black_ratio(orig, e["bbox_px"]), 3)}
                    for e in public]
        run = {}
        if os.path.exists(run_path):
            with open(run_path) as fh:
                run = json.load(fh)
        report.append({
            "file": entry["file"],
            "status": run.get("status"),
            "secrets_removed": f"{sum(1 for d in s_detail if d['black_ratio'] >= 0.92)}/{len(secrets)}",
            "public_preserved": f"{sum(1 for d in p_detail if d['black_ratio'] - d['orig_black_ratio'] <= 0.25)}/{len(public)}",
            "secret_detail": s_detail,
            "public_detail": p_detail,
            "total_elapsed_s": run.get("total_elapsed_s"),
        })
    return report


if __name__ == "__main__":
    print(json.dumps(evaluate(*sys.argv[1:]), indent=2, ensure_ascii=False))
