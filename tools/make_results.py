"""Build RESULTS.md from results/*_run.json + independent verifier.

Verbatim model output is copied from the run reports, never retyped.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tools.evaluate import evaluate

ROOT = os.path.join(os.path.dirname(__file__), "..")
TITLES = {
    "01_transfer_receipt.png": "Example 1 — transfer receipt (name, account, WhatsApp, balance vs public order ID + total)",
    "02_chat_screenshot.png": "Example 2 — chat screenshot (address, email, OTP)",
    "03_shipping_invoice.png": "Example 3 — shipping invoice label (recipient, address, phone vs public invoice + total)",
    "04_tricky_blur_lookalike.png": "Tricky case — blur + 3° rotation + lookalike digits (public Order ID 8801234567 vs private account 8801234568)",
}


def main():
    with open(os.path.join(ROOT, "examples", "ground_truth.json")) as fh:
        truth = {e["file"]: e for e in json.load(fh)}
    scores = {r["file"]: r for r in evaluate()}
    out = ["# RESULTS — ShareSafe Psy (Track 01 · Everyday apps)", "",
           "All data is 100% fictional. Model: `qvac/VisionPsy2-850M-GGUF`",
           "(`VisionPsy2-850M-q4_k_m-imat.gguf` 443 MB + `mmproj-VisionPsy2-850M-q8.gguf`",
           "109 MB) via llama.cpp `llama-server` build b11938, CPU only, `-t 2 -c 8192`,",
           "temperature 0, `enable_thinking=false`, image downscaled to 720px wide for",
           "the model. Device: CPU-only Linux VM, 4 vCPU / 8 GB RAM shared with other",
           "work (server RSS ≈1.1 GB), so wall-clock times are pessimistic vs a quiet",
           "laptop. RapidOCR (local) supplies text geometry; regex policy is a labelled",
           "safety-net. Ground truth is read only by the independent verifier",
           "(`tools/evaluate.py`, pixel coverage), never by the pipeline.", ""]
    out += ["## Summary", "",
            "| Example | Status | Secrets removed | Public preserved | Time |",
            "|---|---|---|---|---|"]
    for fname in TITLES:
        r = scores[fname]
        out.append(f"| {fname} | {r.get('status')} | {r.get('secrets_removed')} | "
                   f"{r.get('public_preserved')} | {r.get('total_elapsed_s')}s |")
    out.append("")
    for fname, title in TITLES.items():
        stem = os.path.splitext(fname)[0]
        with open(os.path.join(ROOT, "results", stem + "_run.json")) as fh:
            run = json.load(fh)
        entry, score = truth[fname], scores[fname]
        out += [f"## {title}", "",
                f"Input: `examples/{fname}` · Redacted: `results/{stem}_redacted.png` · "
                f"Status: **{run['status']}** · Total {run['total_elapsed_s']}s "
                f"(detect {run['detect_elapsed_s']}s, verify {run['verify_elapsed_s']}s)", "",
                "**Expected private:** " + "; ".join(
                    e["text"] for e in entry["elements"] if e["kind"] == "secret"),
                "",
                "**Expected public (keep):** " + "; ".join(
                    e["text"] for e in entry["elements"] if e["kind"] == "public"),
                "",
                "**VisionPsy2 detect output (verbatim):**", "",
                "```json", run["detect_raw"].strip(), "```", "",
                "**Findings applied:**", ""]
        for f in run["findings"]:
            out.append(f"- `[{f['source']}]` {f['type']}: `{f['exact_text']}` "
                       f"bbox={f['bbox']} via {f['located_by']}")
        out += ["", "**Public keep (model):** " +
                ("; ".join(k["exact_text"] for k in run["public_keep"]) or "—"),
                "", "**VisionPsy2 verify output on redacted image (verbatim):**", "",
                "```json", run["verify_raw"].strip(), "```", "",
                f"**Verifier:** secrets removed {score['secrets_removed']}, "
                f"public preserved {score['public_preserved']}. "
                f"Rounds: `{json.dumps(run['rounds'])}`", ""]
    out += ["## What went wrong, and what we changed (honest log)", "",
            "- First prompt (free-form findings) found only 1 of 4 secrets on Example 1.",
            "  A per-category **checklist prompt** fixed completeness (4/4).",
            "- Model bboxes were offset; OCR geometry matching (exact, then fuzzy for",
            "  typos like `Il.` vs `Jl.`) supplies tight boxes. Without OCR the tool",
            "  still runs (`--no-ocr`) but boxes are model-only and unlocated findings",
            "  force `BLOCKED`.",
            "- The verify pass false-flagged public text (invoice ID as account,",
            "  payment total as balance). Deterministic adjudication drops only",
            "  demonstrably-public verifier hits and records every drop in the run JSON.",
            "- Detect missed an address (Ex.2) and a recipient name (Ex.3) in an early",
            "  run; the verify pass caught both and round-2 redaction removed them —",
            "  the fail-closed loop doing its job. Prompt hints for `a.n.` / `Kirim ke:`",
            "  / `alamat saya:` were added afterwards.",
            "- CPU latency is the main cost (~2 min/image on this shared VM, two model",
            "  passes + OCR). A phone/laptop GPU or the 490M model would cut this; we",
            "  kept 850M for accuracy and report times as measured.",
            "",
            "## For Tether Research — one difficult case", "",
            "Lookalike digits under blur/rotation (Example 4): a public Order ID and a",
            "private account number differing by one digit. VisionPsy2 must use the",
            "label, not the digits. Also: category completeness — free-form prompting",
            "stopped after one finding; only an explicit checklist enumerated all",
            "private categories. Better instruction-following on exhaustive listing",
            "would help every privacy/agent use case.", ""]
    with open(os.path.join(ROOT, "RESULTS.md"), "w") as fh:
        fh.write("\n".join(out))
    print("RESULTS.md written")


if __name__ == "__main__":
    main()
