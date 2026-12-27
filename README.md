# ShareSafe Psy — redact before you share, 100% local

**VisionPsy Hackathon: Build Agents That See — Track 01 · Everyday apps**

Everyone shares screenshots: transfer receipts, chat threads, shipping
labels. Every one of them can leak a name, home address, phone, account
number or OTP. Cloud redaction tools ask you to upload the very image you
are trying to protect. ShareSafe Psy never does: **QVAC VisionPsy2-850M runs
on your own device** (llama.cpp, CPU is enough), reads the image, decides
what is private *in context*, blacks it out solid, strips metadata, and
then **looks at its own output again** before it dares to say
`SAFE_TO_SHARE`.

## The context call only a vision model can make

The same ten digits can be a public order ID (keep it — your buyer needs it)
or a private account number (hide it). Regex cannot tell them apart;
VisionPsy2 reads the label and surroundings and can. That judgement — plus
names, addresses and balances that have no pattern at all — is the model's
job. Deterministic code only does what it is good at: geometry, solid
redaction, metadata stripping, and a labelled regex safety-net.

## How it works

1. **Detect** — VisionPsy2-850M (GGUF q4_k_m-imat + q8 mmproj, llama-server
   on `127.0.0.1`, temperature 0, `enable_thinking=false`) answers a
   per-category **privacy checklist** in strict JSON (person_name, address,
   phone, email, account_number, card_number, otp_code, national_id,
   balance, password, date_of_birth — exact text or empty) plus
   `public_keep` (merchant, order ID, totals it deliberately preserved).
   The checklist matters: free-form prompting stopped after one finding in
   our tests; the checklist enumerated every category (see RESULTS.md).
2. **Locate** — optional RapidOCR (local, free) supplies exact text geometry;
   a model finding whose text appears in an OCR line inherits that line's
   tight box (fuzzy matching tolerates typos like `Il.` vs `Jl.`). Without
   OCR, findings cannot be located and the tool fail-closes to `BLOCKED`
   rather than guessing coordinates (`--no-ocr` is for diagnosis).
3. **Safety-net** — regex policy over OCR text (email, Indonesian mobile,
   card, 16-digit ID, account-length digits, OTP) catches pattern-shaped
   secrets the model missed. Every hit is labelled `source=regex_policy`,
   never disguised as a model finding, and public order/invoice lines are
   exempt from the digit rules.
4. **Redact** — solid black boxes (irreversible, not blur), expanded by a
   safety margin, drawn on a fresh RGB canvas so EXIF/metadata cannot
   survive.
5. **Verify, fail-closed** — VisionPsy2 looks at the redacted image and
   lists anything private still readable. If it finds something, a second
   redaction round runs and is verified again. Anything still readable, or
   a finding that could not be located, means **`BLOCKED` — do not share**.
   Unparseable model output means `NEEDS_REVIEW`. The tool never claims
   safety it did not check.
6. **You stay in control** — the local web UI shows before/after and a
   findings table; unticking a finding re-redacts and re-verifies.

## Run it ($0, no GPU, no API key)

```bash
./scripts/setup.sh          # venv + weights (551 MB) + CPU llama.cpp build
./scripts/serve.sh          # terminal 1: VisionPsy2 on 127.0.0.1:8080
.venv/bin/python -m sharesafe.app        # terminal 2: UI on 127.0.0.1:8765
# or headless:
.venv/bin/python -m sharesafe.cli examples/01_transfer_receipt.png \
  -o /tmp/redacted.png --report /tmp/report.json
```

Reproduce the judged results:

```bash
.venv/bin/python tools/make_examples.py   # 100% fictional dataset + ground truth
.venv/bin/python tools/run_examples.py    # pipeline on all 4 examples (model must be serving)
.venv/bin/python tools/evaluate.py        # independent pixel-coverage verifier
.venv/bin/python tests/test_core.py       # 11 unit tests, no model needed
```

## What each tool did

| Piece | Role |
|---|---|
| **VisionPsy2-850M** | Semantic detection (private vs public in context), public-keep list, verify pass on its own output |
| llama.cpp `llama-server` | Local inference runtime (pinned tag `b11938`, as in QVAC's scripts) |
| RapidOCR (optional) | Text geometry only — where words are, never what they mean |
| Regex policy | Labelled safety-net for pattern-shaped secrets |
| Pillow + stdlib | Redaction, metadata strip, web UI, CLI |

Device used for RESULTS.md: CPU-only Linux VM, 4 vCPU, 8 GB RAM (shared),
llama-server `-t 2 -c 8192`, image tokens 64–4096. Prompt: see
`sharesafe/core.py` (`DETECT_PROMPT`, `VERIFY_PROMPT`) — verbatim in every
run report.

## Honest limits

- A small local model can miss things; that is exactly why the verify pass
  is fail-closed and why `BLOCKED` exists. Treat `SAFE_TO_SHARE` as
  "nothing private was found readable", not a guarantee.
- Handwriting, heavy occlusion and non-Latin scripts are untested.
- Faces, license plates and QR codes are out of scope for this version.
- All example data is fictional. Never test with real documents you would
  not share — even though nothing leaves the device, good habits matter.

## Results

See [RESULTS.md](RESULTS.md): three required examples + one tricky case
(blur, rotation, lookalike order/account digits), verbatim model output,
independent verifier metrics.
