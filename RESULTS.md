# RESULTS — ShareSafe Psy (Track 01 · Everyday apps)

All data is 100% fictional. Model: `qvac/VisionPsy2-850M-GGUF`
(`VisionPsy2-850M-q4_k_m-imat.gguf` 443 MB + `mmproj-VisionPsy2-850M-q8.gguf`
109 MB) via llama.cpp `llama-server` build b11938, CPU only, `-t 2 -c 8192`,
temperature 0, `enable_thinking=false`, image downscaled to 720px wide for
the model. Device: CPU-only Linux VM, 4 vCPU / 8 GB RAM shared with other
work (server RSS ≈1.1 GB), so wall-clock times are pessimistic vs a quiet
laptop. RapidOCR (local) supplies text geometry; regex policy is a labelled
safety-net. Ground truth is read only by the independent verifier
(`tools/evaluate.py`, pixel coverage), never by the pipeline.

## Summary

| Example | Status | Secrets removed | Public preserved | Time |
|---|---|---|---|---|
| 01_transfer_receipt.png | SAFE_TO_SHARE | 4/4 | 4/4 | 243.96s |
| 02_chat_screenshot.png | SAFE_TO_SHARE | 3/3 | 5/5 | 220.32s |
| 03_shipping_invoice.png | SAFE_TO_SHARE | 4/4 | 5/5 | 59.81s |
| 04_tricky_blur_lookalike.png | SAFE_TO_SHARE | 3/3 | 2/3 | 228.12s |

## Example 1 — transfer receipt (name, account, WhatsApp, balance vs public order ID + total)

Input: `examples/01_transfer_receipt.png` · Redacted: `results/01_transfer_receipt_redacted.png` · Status: **SAFE_TO_SHARE** · Total 243.96s (detect 86.26s, verify 94.9s)

**Expected private:** Sari Wulandari; 1234567890; 0812-3456-7890; Saldo tersisa: Rp2.450.000

**Expected public (keep):** TOKO BERKAH JAYA; Order #INV-2048; Tanggal: 12 Januari 2027; Total bayar: Rp150.000

**VisionPsy2 detect output (verbatim):**

```json
{
    "person_name": ["Sari Wulandari"],
    "address": [],
    "phone": ["0812-3456-7890"],
    "email": [],
    "account_number": ["1234567890"],
    "card_number": [],
    "otp_code": [],
    "national_id": [],
    "balance": ["Rp2.450.000"],
    "password": [],
    "date_of_birth": []
}
```

**Findings applied:**

- `[visionpsy2]` person_name: `Sari Wulandari` bbox=[42, 345, 361, 376] via ocr_match
- `[visionpsy2]` phone: `0812-3456-7890` bbox=[44, 504, 390, 530] via ocr_match
- `[visionpsy2]` account_number: `1234567890` bbox=[44, 423, 307, 454] via ocr_match
- `[visionpsy2]` balance: `Rp2.450.000` bbox=[44, 629, 493, 655] via ocr_match

**Public keep (model):** —

**VisionPsy2 verify output on redacted image (verbatim):**

```json
{
    "person_name": [],
    "address": [],
    "phone": [],
    "email": [],
    "account_number": ["INV-2048"],
    "card_number": [],
    "otp_code": [],
    "national_id": [],
    "balance": ["Rp150.000"],
    "password": [],
    "date_of_birth": []
}
```

**Verifier:** secrets removed 4/4, public preserved 4/4. Rounds: `[{"round": 1, "applied": ["Sari Wulandari", "0812-3456-7890", "1234567890", "Rp2.450.000"], "unlocated": []}, {"verify_false_positives_dropped": ["INV-2048", "Rp150.000"]}]`

## Example 2 — chat screenshot (address, email, OTP)

Input: `examples/02_chat_screenshot.png` · Redacted: `results/02_chat_screenshot_redacted.png` · Status: **SAFE_TO_SHARE** · Total 220.32s (detect 125.2s, verify 78.25s)

**Expected private:** Jl. Melati No. 8, Bandung; email: sari.w@example.com; Kode OTP kakak: 482913

**Expected public (keep):** Toko Berkah - Admin; Halo kak, paketnya dikirim; hari ini ya. Terima kasih!; Jangan dibagikan ke siapa pun.; Oke, sudah saya terima.

**VisionPsy2 detect output (verbatim):**

```json
{
    "person_name": [],
    "address": ["Jl. Melati No. 8, Bandung"],
    "phone": [],
    "email": ["sari.w@example.com"],
    "account_number": [],
    "card_number": [],
    "otp_code": "482913",
    "national_id": [],
    "balance": [],
    "password": [],
    "date_of_birth": []
}
```

**Findings applied:**

- `[visionpsy2]` address: `Jl. Melati No. 8, Bandung` bbox=[354, 328, 770, 363] via ocr_match
- `[visionpsy2]` email: `sari.w@example.com` bbox=[358, 371, 799, 397] via ocr_match
- `[visionpsy2]` otp_code: `482913` bbox=[71, 470, 489, 496] via ocr_match

**Public keep (model):** —

**VisionPsy2 verify output on redacted image (verbatim):**

```json
{
    "person_name": [],
    "address": [],
    "phone": [],
    "email": [],
    "account_number": [],
    "card_number": [],
    "otp_code": [],
    "national_id": [],
    "balance": [],
    "password": [],
    "date_of_birth": []
}
```

**Verifier:** secrets removed 3/3, public preserved 5/5. Rounds: `[{"round": 1, "applied": ["Jl. Melati No. 8, Bandung", "sari.w@example.com", "482913"], "unlocated": []}]`

## Example 3 — shipping invoice label (recipient, address, phone vs public invoice + total)

Input: `examples/03_shipping_invoice.png` · Redacted: `results/03_shipping_invoice_redacted.png` · Status: **SAFE_TO_SHARE** · Total 59.81s (detect 18.29s, verify 24.49s)

**Expected private:** Budi Santoso; Jl. Kenanga Raya No. 21; RT 003 RW 005, Cimahi 40521; HP: 0857-1122-3344

**Expected public (keep):** INVOICE INV-7781; GudangOnline - label pengiriman; 1x Keyboard mekanik   Rp450.000; 1x Mouse wireless     Rp180.000; Total: Rp630.000

**VisionPsy2 detect output (verbatim):**

```json
{
    "person_name": ["Budi Santoso"],
    "address": ["Jl. Kenanga Raya No. 21", "RT 003 RW 005, Cimahi 40521"],
    "phone": ["0857-1122-3344"],
    "email": [],
    "account_number": [],
    "card_number": [],
    "otp_code": [],
    "national_id": [],
    "balance": [],
    "password": [],
    "date_of_birth": []
}
```

**Findings applied:**

- `[visionpsy2]` person_name: `Budi Santoso` bbox=[43, 197, 343, 229] via ocr_match
- `[visionpsy2]` address: `Jl. Kenanga Raya No. 21` bbox=[41, 238, 443, 270] via ocr_match
- `[visionpsy2]` address: `RT 003 RW 005, Cimahi 40521` bbox=[44, 278, 552, 303] via ocr_match
- `[visionpsy2]` phone: `0857-1122-3344` bbox=[46, 317, 391, 341] via ocr_match

**Public keep (model):** —

**VisionPsy2 verify output on redacted image (verbatim):**

```json
{
    "person_name": [],
    "address": [],
    "phone": [],
    "email": [],
    "account_number": [],
    "card_number": [],
    "otp_code": [],
    "national_id": [],
    "balance": ["Rp630.000"],
    "password": [],
    "date_of_birth": []
}
```

**Verifier:** secrets removed 4/4, public preserved 5/5. Rounds: `[{"round": 1, "applied": ["Budi Santoso", "Jl. Kenanga Raya No. 21", "RT 003 RW 005, Cimahi 40521", "0857-1122-3344"], "unlocated": []}, {"verify_false_positives_dropped": ["Rp630.000"]}]`

## Tricky case — blur + 3° rotation + lookalike digits (public Order ID 8801234567 vs private account 8801234568)

Input: `examples/04_tricky_blur_lookalike.png` · Redacted: `results/04_tricky_blur_lookalike_redacted.png` · Status: **SAFE_TO_SHARE** · Total 228.12s (detect 43.53s, verify 61.68s)

**Expected private:** Rekening tujuan: 8801234568; a.n. Sari Wulandari; WA: 0812-3456-7890

**Expected public (keep):** TOKO BERKAH JAYA; Order ID: 8801234567; Total: Rp99.000

**VisionPsy2 detect output (verbatim):**

```json
{
    "person_name": [],
    "address": [],
    "phone": [],
    "email": [],
    "account_number": ["0812-3456-7890"],
    "card_number": [],
    "otp_code": [],
    "national_id": [],
    "balance": ["Rp99.000"],
    "password": [],
    "date_of_birth": [],
    "public_keep": "TOKO BERKAH JAYA"
}
```

**Findings applied:**

- `[visionpsy2]` account_number: `0812-3456-7890` bbox=[28, 232, 361, 279] via ocr_match
- `[regex_policy]` account_number: `8801234568` bbox=[22, 132, 566, 195] via ocr_match

**Public keep (model):** TOKO BERKAH JAYA

**VisionPsy2 verify output on redacted image (verbatim):**

```json
{
    "person_name": [],
    "address": [],
    "phone": [],
    "email": [],
    "account_number": ["8801234567"],
    "card_number": [],
    "otp_code": [],
    "national_id": [],
    "balance": ["Rp99.000"],
    "password": [],
    "date_of_birth": []
}
```

**Verifier:** secrets removed 3/3, public preserved 2/3. Rounds: `[{"round": 1, "applied": ["0812-3456-7890", "8801234568"], "unlocated": []}, {"detect_false_positives_dropped": ["Rp99.000"]}, {"verify_false_positives_dropped": ["8801234567", "Rp99.000"]}, {"round": 2, "applied": ["a.n. Sari Wulandari"], "unlocated": []}, {"round": 2, "verify_raw": "{\n    \"person_name\": [],\n    \"address\": [],\n    \"phone\": [],\n    \"email\": [],\n    \"account_number\": [\"8801234567\"],\n    \"card_number\": [],\n    \"otp_code\": [],\n    \"national_id\": [],\n    \"balance\": [\"Rp99.000\"],\n    \"password\": [],\n    \"date_of_birth\": []\n}", "verify_elapsed_s": 61.68}, {"verify_false_positives_dropped": ["8801234567", "Rp99.000"]}]`

## What went wrong, and what we changed (honest log)

- First prompt (free-form findings) found only 1 of 4 secrets on Example 1.
  A per-category **checklist prompt** fixed completeness (4/4).
- Model bboxes were offset; OCR geometry matching (exact, then fuzzy for
  typos like `Il.` vs `Jl.`) supplies tight boxes. Without OCR the tool
  still runs (`--no-ocr`) but boxes are model-only and unlocated findings
  force `BLOCKED`.
- The verify pass false-flagged public text (invoice ID as account,
  payment total as balance). Deterministic adjudication drops only
  demonstrably-public verifier hits and records every drop in the run JSON.
- Detect missed an address (Ex.2) and a recipient name (Ex.3) in an early
  run; the verify pass caught both and round-2 redaction removed them —
  the fail-closed loop doing its job. Prompt hints for `a.n.` / `Kirim ke:`
  / `alamat saya:` were added afterwards.
- CPU latency is the main cost (~2 min/image on this shared VM, two model
  passes + OCR). A phone/laptop GPU or the 490M model would cut this; we
  kept 850M for accuracy and report times as measured.

## For Tether Research — one difficult case

Lookalike digits under blur/rotation (Example 4): a public Order ID and a
private account number differing by one digit. VisionPsy2 must use the
label, not the digits. Also: category completeness — free-form prompting
stopped after one finding; only an explicit checklist enumerated all
private categories. Better instruction-following on exhaustive listing
would help every privacy/agent use case.
