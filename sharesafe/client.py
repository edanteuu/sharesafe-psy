"""Localhost llama-server client (OpenAI-compatible) + optional RapidOCR locator.

VisionPsy2 does the semantic work (what is private, in context).
RapidOCR, when installed, only supplies text geometry (where the words are)
and feeds the regex safety-net. Without it, model bboxes are used as-is.
"""
from __future__ import annotations

import base64
import io
import json
import time
import urllib.request

from PIL import Image

from .core import DETECT_PROMPT, VERIFY_PROMPT, parse_checklist


class VisionPsyClient:
    def __init__(self, base_url="http://127.0.0.1:8080/v1", model="VisionPsy2-850M",
                 timeout=600):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def _ask(self, img: Image.Image, prompt: str, max_tokens=700):
        # Downscale for the model: 720px wide keeps text readable and roughly
        # halves CPU latency vs full resolution (measured in RESULTS.md).
        if img.width > 720:
            img = img.resize((720, int(img.height * 720 / img.width)))
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": [
                {"type": "image_url",
                 "image_url": {"url": f"data:image/png;base64,{b64}"}},
                {"type": "text", "text": prompt},
            ]}],
            "temperature": 0,
            "max_tokens": max_tokens,
        }
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode())
        elapsed = time.time() - t0
        raw = data["choices"][0]["message"]["content"]
        return raw, elapsed, data.get("usage", {})

    def detect(self, img):
        raw, elapsed, usage = self._ask(img, DETECT_PROMPT)
        findings, keep, ok = parse_checklist(raw, source="visionpsy2")
        return {"raw": raw, "findings": findings, "public_keep": keep,
                "parse_ok": ok, "elapsed_s": round(elapsed, 2), "usage": usage}

    def verify(self, img):
        raw, elapsed, usage = self._ask(img, VERIFY_PROMPT)
        remaining, _keep, ok = parse_checklist(raw, source="verify_pass")
        return {"raw": raw, "remaining": remaining, "parse_ok": ok,
                "elapsed_s": round(elapsed, 2), "usage": usage}


_ocr_engine = None
_ocr_tried = False


def ocr_lines(img: Image.Image):
    """Return [{text, bbox 0-1000, score}] via RapidOCR if available, else []."""
    global _ocr_engine, _ocr_tried
    if not _ocr_tried:
        _ocr_tried = True
        try:
            from rapidocr_onnxruntime import RapidOCR
            _ocr_engine = RapidOCR()
        except Exception:
            _ocr_engine = None
    if _ocr_engine is None:
        return []
    import numpy as np  # rapidocr dependency, present iff rapidocr is
    arr = np.array(img.convert("RGB"))
    result, _elapse = _ocr_engine(arr)
    W, H = img.size
    lines = []
    for box, text, score in result or []:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        lines.append({
            "text": text, "score": float(score),
            "bbox": [round(min(xs) / W * 1000), round(min(ys) / H * 1000),
                     round(max(xs) / W * 1000), round(max(ys) / H * 1000)],
        })
    return lines
