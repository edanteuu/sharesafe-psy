"""Core logic: prompt, tolerant JSON parsing, regex safety-net policy,
bbox handling, solid redaction, metadata stripping.

No network here. The only model call lives in client.py (localhost llama-server).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, asdict
from typing import Optional

from PIL import Image, ImageDraw

SENSITIVE_TYPES = {
    "person_name", "address", "phone", "email", "account_number",
    "card_number", "otp_code", "national_id", "balance", "password",
    "date_of_birth", "other_private",
}

DETECT_PROMPT = """Look at the image carefully, top to bottom. It is a screenshot or
document someone wants to share publicly. Answer this privacy checklist.
For each category, list the exact private text visible in the image
(copy characters exactly), or an empty list if absent. Check every
category separately; do not stop early. A category can have several items.
Categories:
- person_name: a person's full name (not a shop/merchant name; includes names after "a.n.", "Nama penerima:", "Kirim ke:")
- address: home/street address lines (includes address after "alamat saya:" or "Kirim ke:")
- phone: personal phone/WhatsApp numbers
- email: email addresses
- account_number: bank account numbers (labelled Rekening/Account;
  NOT a public Order/Invoice ID)
- card_number: payment card numbers
- otp_code: OTP/PIN codes
- national_id: national ID numbers
- balance: remaining account balance (Saldo), NOT the payment total
- password: passwords
- date_of_birth: dates of birth
Also list public_keep: merchant/shop name, public order/invoice ID,
payment total - exact text that is safe to share.
Reply ONLY JSON, no markdown:
{"person_name":[],"address":[],"phone":[],"email":[],"account_number":[],"card_number":[],"otp_code":[],"national_id":[],"balance":[],"password":[],"date_of_birth":[],"public_keep":[]}"""

VERIFY_PROMPT = """This image has already been redacted with black boxes. Look ONLY at the
still-visible text; text under a black box is not readable, do not guess it.
Answer this privacy checklist for what is STILL readable. For each category
list the exact private text still visible, or an empty list if none.
Categories: person_name (not merchant), address, phone, email,
account_number (Rekening/Account, not public Order/Invoice ID),
card_number, otp_code, national_id, balance (Saldo, not payment total),
password, date_of_birth.
Reply ONLY JSON, no markdown:
{"person_name":[],"address":[],"phone":[],"email":[],"account_number":[],"card_number":[],"otp_code":[],"national_id":[],"balance":[],"password":[],"date_of_birth":[]}"""

CHECKLIST_TYPES = ["person_name", "address", "phone", "email", "account_number",
                   "card_number", "otp_code", "national_id", "balance",
                   "password", "date_of_birth"]


def parse_checklist(raw: str, source: str = "visionpsy2"):
    """Parse checklist JSON -> (findings, public_keep, parse_ok). Never raises.
    Findings carry exact_text only; geometry comes from OCR matching."""
    data = _extract_json(raw)
    if not isinstance(data, dict):
        return [], [], False
    findings = []
    for ftype in CHECKLIST_TYPES:
        vals = data.get(ftype)
        if vals is None:
            continue
        if isinstance(vals, str):
            vals = [vals]
        if not isinstance(vals, list):
            continue
        for v in vals:
            text = str(v).strip()
            if text and text.lower() not in ("null", "none", "-"):
                findings.append(Finding(type=ftype, exact_text=text, bbox=None,
                                        reason=f"checklist category {ftype}",
                                        confidence=0.9, source=source,
                                        located_by="unlocated"))
    keep = []
    raw_keep = data.get("public_keep") or []
    if isinstance(raw_keep, str):
        raw_keep = [p.strip() for p in raw_keep.split(",") if p.strip()]
    for v in raw_keep:
        if isinstance(v, dict):
            text = str(v.get("exact_text") or "").strip()
            reason = str(v.get("reason") or "")
        else:
            text, reason = str(v).strip(), "model marked public"
        if text:
            keep.append({"exact_text": text, "reason": reason})
    return findings, keep, True


@dataclass
class Finding:
    type: str
    exact_text: str
    bbox: Optional[list] = None          # [x1,y1,x2,y2] in 0-1000 space
    reason: str = ""
    confidence: float = 0.0
    source: str = "visionpsy2"           # visionpsy2 | regex_policy | verify_pass
    enabled: bool = True
    located_by: str = "model_bbox"       # model_bbox | ocr_match | unlocated

    def to_dict(self):
        return asdict(self)


def _extract_json(text: str):
    """Tolerant extraction: strip fences, find outermost {...}, repair trailing commas."""
    if not text:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I)
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end <= start:
        return None
    chunk = t[start:end + 1]
    for candidate in (chunk, re.sub(r",\s*([}\]])", r"\1", chunk)):
        try:
            return json.loads(candidate)
        except Exception:
            continue
    return None


def _clean_bbox(b):
    if not (isinstance(b, (list, tuple)) and len(b) == 4):
        return None
    try:
        vals = [float(v) for v in b]
    except (TypeError, ValueError):
        return None
    # Some models emit 0-1 floats; normalise to 0-1000.
    if all(0.0 <= v <= 1.0 for v in vals):
        vals = [v * 1000 for v in vals]
    x1, y1, x2, y2 = vals
    x1, x2 = sorted((max(0, min(1000, x1)), max(0, min(1000, x2))))
    y1, y2 = sorted((max(0, min(1000, y1)), max(0, min(1000, y2))))
    if x2 - x1 < 2 or y2 - y1 < 2:
        return None
    return [round(x1), round(y1), round(x2), round(y2)]


def parse_findings(raw: str, source: str = "visionpsy2"):
    """Return (findings, public_keep, parse_ok). Never raises."""
    data = _extract_json(raw)
    if not isinstance(data, dict):
        return [], [], False
    findings = []
    for item in data.get("findings") or data.get("remaining") or []:
        if not isinstance(item, dict):
            continue
        text = str(item.get("exact_text") or item.get("text") or "").strip()
        if not text:
            continue
        ftype = str(item.get("type") or "other_private").strip().lower()
        if ftype not in SENSITIVE_TYPES:
            ftype = "other_private"
        try:
            conf = float(item.get("confidence", 0.0))
        except (TypeError, ValueError):
            conf = 0.0
        findings.append(Finding(
            type=ftype, exact_text=text, bbox=_clean_bbox(item.get("bbox")),
            reason=str(item.get("reason") or "")[:200],
            confidence=max(0.0, min(1.0, conf)), source=source))
    keep = []
    for item in data.get("public_keep") or []:
        if isinstance(item, dict) and str(item.get("exact_text") or "").strip():
            keep.append({"exact_text": str(item["exact_text"]).strip(),
                         "reason": str(item.get("reason") or "")[:200]})
    return findings, keep, True


# --- Regex safety-net policy -------------------------------------------------
# Deterministic patterns over OCR text (geometry from OCR). These are a
# safety net only: they cannot judge context, so every hit is labelled
# source="regex_policy" and the user can toggle it off in the UI.
_POLICY = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("phone", re.compile(r"(?:\+62|62|0)8\d{2}[- .]?\d{3,4}[- .]?\d{3,5}\b")),
    ("card_number", re.compile(r"\b(?:\d{4}[- ]){3}\d{4}\b")),
    ("national_id", re.compile(r"\b\d{16}\b")),
    ("account_number", re.compile(r"\b\d{10,15}\b")),
    ("otp_code", re.compile(r"(?i)\b(?:otp|kode|pin)\D{0,12}(\d{4,8})\b")),
]
_PUBLIC_HINT = re.compile(r"(?i)(order\s*id|order|invoice|inv[-#]|trx|transaction|receipt|ref)")


def policy_scan(ocr_lines):
    """ocr_lines: [{text, bbox(0-1000)}]. Returns regex Findings with OCR bbox."""
    out = []
    for line in ocr_lines or []:
        text = str(line.get("text") or "")
        if _PUBLIC_HINT.search(text) and not re.search(r"(?i)rekening|account|akun", text):
            # A labelled public order/invoice line: digits here are the public
            # ID the model is asked to keep. Email/phone patterns still apply.
            patterns = [p for p in _POLICY if p[0] in ("email", "phone")]
        else:
            patterns = _POLICY
        for ftype, pat in patterns:
            for m in pat.finditer(text):
                hit = m.group(1) if m.groups() else m.group(0)
                out.append(Finding(type=ftype, exact_text=hit, bbox=line.get("bbox"),
                                   reason=f"regex safety-net on OCR line: {text[:80]}",
                                   confidence=0.6, source="regex_policy",
                                   located_by="ocr_match"))
                break  # one hit per type per line is enough; bbox is the line
    return out


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def merge_findings(model_findings, policy_findings, ocr_lines):
    """Dedupe by normalised text; prefer OCR geometry when the model's
    exact_text is found inside an OCR line (precise box, honest source)."""
    merged, seen = [], {}
    for f in list(model_findings) + list(policy_findings):
        key = _norm(f.exact_text)
        if not key:
            continue
        if key in seen:
            # Keep the earlier (model) finding; upgrade its box if policy/OCR has one.
            prev = seen[key]
            if prev.bbox is None and f.bbox is not None:
                prev.bbox, prev.located_by = f.bbox, f.located_by
            continue
        seen[key] = f
        merged.append(f)
    # Locate findings in OCR lines for tighter boxes. Exact containment
    # first, then fuzzy token overlap (model/OCR typos like Il. vs Jl.).
    import difflib
    for f in merged:
        if f.bbox is not None and f.located_by == "ocr_match":
            continue
        key = _norm(f.exact_text)
        best, best_score = None, 0.0
        for line in ocr_lines or []:
            if not line.get("bbox"):
                continue
            line_norm = _norm(str(line.get("text") or ""))
            if key and key in line_norm:
                best, best_score = line, 1.0
                break
            score = difflib.SequenceMatcher(None, key, line_norm).ratio()
            if score > best_score:
                best, best_score = line, score
        if best is not None and best_score >= 0.62:
            f.bbox, f.located_by = best["bbox"], "ocr_match"
        elif f.bbox is None:
            f.located_by = "unlocated"
    return merged


def expand_bbox(bbox, pad_x=12, pad_y=7):
    x1, y1, x2, y2 = bbox
    return [max(0, x1 - pad_x), max(0, y1 - pad_y),
            min(1000, x2 + pad_x), min(1000, y2 + pad_y)]


def redact_image(img: Image.Image, findings, pad_x=12, pad_y=7):
    """Solid black boxes (irreversible, not blur). Returns (image, applied, unlocated).
    Output is a fresh RGB image: EXIF/metadata cannot survive."""
    out = Image.new("RGB", img.size, "white")
    out.paste(img.convert("RGB"), (0, 0))
    draw = ImageDraw.Draw(out)
    W, H = img.size
    applied, unlocated = [], []
    for f in findings:
        if not f.enabled:
            continue
        if not f.bbox:
            unlocated.append(f)
            continue
        x1, y1, x2, y2 = expand_bbox(f.bbox, pad_x, pad_y)
        draw.rectangle([x1 / 1000 * W, y1 / 1000 * H, x2 / 1000 * W, y2 / 1000 * H],
                       fill=(0, 0, 0))
        applied.append(f)
    return out, applied, unlocated
