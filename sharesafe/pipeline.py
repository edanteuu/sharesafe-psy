"""End-to-end pipeline with fail-closed verification loop.

Status semantics (never over-claim):
  SAFE_TO_SHARE  - verify pass found nothing private still readable
  BLOCKED        - private text still readable after 2 redaction rounds,
                   or a finding could not be located; do not share
  NEEDS_REVIEW   - model output unparseable; human must look
"""
from __future__ import annotations

import time

from .client import ocr_lines
from .core import _norm, merge_findings, policy_scan, redact_image

import re as _re
_PUBLIC_ID = _re.compile(r"(?i)^(inv|ord|order|trx|ref)[-# ]?\d")
_PUBLIC_LINE = _re.compile(r"(?i)(order\s*id|order|invoice|total)")
_PRIVATE_LINE = _re.compile(r"(?i)\b(rekening|account|saldo|balance|whatsapp|otp|alamat|address)\b")


def _adjudicate_verify(remaining, public_keep, lines):
    """Drop verifier false positives that are demonstrably public: text the
    detector marked public_keep, public order/invoice ID shapes, or amounts
    on a payment-total line. Recorded, never silently hidden."""
    keep_norms = {_norm(k["exact_text"]) for k in public_keep}
    kept, dropped = [], []
    for f in remaining:
        line_text = next((str(l.get("text") or "") for l in lines or []
                          if _norm(f.exact_text) in _norm(str(l.get("text") or ""))), "")
        if (_norm(f.exact_text) in keep_norms or _PUBLIC_ID.match(f.exact_text.strip())
                or (_PUBLIC_LINE.search(line_text) and not _PRIVATE_LINE.search(line_text))):
            dropped.append(f.exact_text)
        else:
            kept.append(f)
    return kept, dropped


def run_pipeline(img, client, use_ocr=True, disabled_texts=()):
    t0 = time.time()
    det = client.detect(img)
    lines = ocr_lines(img) if use_ocr else []
    policy = policy_scan(lines)
    det_findings, det_dropped = _adjudicate_verify(det["findings"], det["public_keep"], lines)
    findings = merge_findings(det_findings, policy, lines)
    for f in findings:
        if f.exact_text in disabled_texts:
            f.enabled = False

    redacted, applied, unlocated = redact_image(img, findings)
    rounds = [{"round": 1, "applied": [f.exact_text for f in applied],
               "unlocated": [f.exact_text for f in unlocated]}]
    if det_dropped:
        rounds.append({"detect_false_positives_dropped": det_dropped})

    ver = client.verify(redacted)
    remaining, dropped = _adjudicate_verify(ver["remaining"], det["public_keep"], lines)
    if dropped:
        rounds.append({"verify_false_positives_dropped": dropped})
    if remaining:
        # Fail-closed round 2: redact whatever the verifier still sees.
        # Locate verifier findings geometrically via OCR on the redacted image.
        remaining = merge_findings(remaining, [], ocr_lines(redacted) if use_ocr else [])
        for f in remaining:
            f.enabled = True
        redacted2, applied2, unlocated2 = redact_image(redacted, remaining)
        rounds.append({"round": 2, "applied": [f.exact_text for f in applied2],
                       "unlocated": [f.exact_text for f in unlocated2]})
        redacted = redacted2
        ver2 = client.verify(redacted)
        rounds.append({"round": 2, "verify_raw": ver2["raw"],
                       "verify_elapsed_s": ver2["elapsed_s"]})
        remaining, dropped2 = _adjudicate_verify(ver2["remaining"], det["public_keep"], lines)
        if dropped2:
            rounds.append({"verify_false_positives_dropped": dropped2})
        ver = ver2

    if not det["parse_ok"] or not ver["parse_ok"]:
        status = "NEEDS_REVIEW"
    elif remaining or unlocated:
        status = "BLOCKED"
    else:
        status = "SAFE_TO_SHARE"

    return {
        "status": status,
        "redacted": redacted,
        "findings": findings,
        "public_keep": det["public_keep"],
        "detect_raw": det["raw"], "detect_elapsed_s": det["elapsed_s"],
        "detect_parse_ok": det["parse_ok"],
        "verify_raw": ver["raw"], "verify_elapsed_s": ver["elapsed_s"],
        "remaining": remaining,
        "ocr_lines": lines,
        "rounds": rounds,
        "total_elapsed_s": round(time.time() - t0, 2),
    }
