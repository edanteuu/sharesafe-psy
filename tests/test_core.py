"""Unit tests without the model: parser, policy, merge, redaction, verifier."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PIL import Image

from sharesafe.core import (Finding, expand_bbox, merge_findings, parse_checklist, parse_findings,
                            policy_scan, redact_image)
from tools.evaluate import black_ratio


def test_parse_clean_json():
    raw = ('{"findings":[{"type":"phone","exact_text":"0812-3456-7890",'
           '"bbox":[100,200,400,240],"reason":"WA","confidence":0.9}],'
           '"public_keep":[{"exact_text":"Order #INV-2048","reason":"public"}]}')
    findings, keep, ok = parse_findings(raw)
    assert ok and len(findings) == 1 and findings[0].bbox == [100, 200, 400, 240]
    assert keep[0]["exact_text"] == "Order #INV-2048"


def test_parse_fenced_and_trailing_comma_and_float_bbox():
    raw = ('```json\n{"findings":[{"type":"email","exact_text":"a@b.co",'
           '"bbox":[0.1,0.2,0.4,0.24],},]}\n```')
    findings, _keep, ok = parse_findings(raw)
    assert ok and findings[0].bbox == [100, 200, 400, 240]


def test_parse_garbage_never_raises():
    findings, keep, ok = parse_findings("I cannot see any private data here.")
    assert not ok and findings == [] and keep == []


def test_parse_unknown_type_coerced():
    raw = '{"findings":[{"type":"secret_stuff","exact_text":"X123","bbox":[1,1,50,50]}]}'
    findings, _k, ok = parse_findings(raw)
    assert ok and findings[0].type == "other_private"


def test_policy_catches_phone_email_and_skips_public_order_digits():
    lines = [
        {"text": "Order ID: 8801234567", "bbox": [10, 10, 500, 60]},
        {"text": "WA: 0812-3456-7890", "bbox": [10, 80, 500, 130]},
        {"text": "email sari.w@example.com", "bbox": [10, 150, 500, 200]},
    ]
    hits = policy_scan(lines)
    texts = {h.exact_text for h in hits}
    assert "0812-3456-7890" in texts and "sari.w@example.com" in texts
    assert "8801234567" not in texts  # public order ID preserved by policy
    assert all(h.source == "regex_policy" for h in hits)


def test_policy_account_line_not_skipped():
    lines = [{"text": "Rekening tujuan: 8801234568", "bbox": [10, 10, 600, 60]}]
    hits = policy_scan(lines)
    assert any(h.exact_text == "8801234568" for h in hits)


def test_merge_dedupes_and_locates_via_ocr():
    model = [Finding(type="person_name", exact_text="Sari Wulandari", bbox=None)]
    lines = [{"text": "a.n. Sari Wulandari", "bbox": [40, 300, 420, 350]}]
    merged = merge_findings(model, [], lines)
    assert merged[0].bbox == [40, 300, 420, 350]
    assert merged[0].located_by == "ocr_match"


def test_merge_unlocated_flagged():
    model = [Finding(type="person_name", exact_text="Nobody Here", bbox=None)]
    merged = merge_findings(model, [], [])
    assert merged[0].located_by == "unlocated"


def test_redact_solid_and_strips_metadata():
    img = Image.new("RGB", (1000, 1000), "white")
    img.info["exif"] = b"fake-exif"
    f = Finding(type="phone", exact_text="0812", bbox=[100, 100, 300, 150])
    out, applied, unlocated = redact_image(img, [f])
    assert len(applied) == 1 and not unlocated
    assert out.info == {}  # fresh image: no metadata survives
    assert black_ratio(out, [100, 100, 300, 150]) == 1.0
    assert black_ratio(out, [600, 600, 900, 900]) == 0.0


def test_redact_disabled_and_unlocated():
    img = Image.new("RGB", (500, 500), "white")
    off = Finding(type="phone", exact_text="x", bbox=[0, 0, 100, 100], enabled=False)
    lost = Finding(type="phone", exact_text="y", bbox=None)
    _out, applied, unlocated = redact_image(img, [off, lost])
    assert applied == [] and unlocated == [lost]


def test_expand_bbox_clamps():
    assert expand_bbox([0, 0, 1000, 1000]) == [0, 0, 1000, 1000]
    assert expand_bbox([100, 100, 200, 200], 10, 5) == [90, 95, 210, 205]


def test_parse_checklist_arrays_and_nulls():
    raw = ('{"person_name":["Sari Wulandari"],"phone":"0812-3456-7890",'
           '"email":null,"balance":["Rp2.450.000"],'
           '"public_keep":["TOKO BERKAH JAYA","INV-2048"]}')
    findings, keep, ok = parse_checklist(raw)
    assert ok and len(findings) == 3
    assert {f.type for f in findings} == {"person_name", "phone", "balance"}
    assert len(keep) == 2


def test_parse_checklist_garbage():
    findings, keep, ok = parse_checklist("no json here")
    assert not ok and findings == [] and keep == []


def test_merge_fuzzy_locate_verify_pass():
    f = Finding(type="address", exact_text="Il. Melati No. 8, Bandung",
                source="verify_pass")
    merged = merge_findings([f], [], [{"text": "Jl. Melati No. 8, Bandung",
                                       "bbox": [354, 328, 770, 363]}])
    assert merged[0].bbox == [354, 328, 770, 363]


def test_policy_orderid_no_space_is_public():
    hits = policy_scan([{"text": "OrderID:8801234567", "bbox": [0, 0, 10, 10]},
                        {"text": "Rekening tujuan: 8801234568", "bbox": [0, 20, 10, 30]}])
    assert [h.exact_text for h in hits] == ["8801234568"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print("PASS", fn.__name__)
    print(f"{len(fns)}/{len(fns)} tests passed")
