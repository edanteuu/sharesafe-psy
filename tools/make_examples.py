"""Generate 100% fictional example images + ground_truth.json.

Ground-truth boxes are ONLY for the independent verifier (tools/evaluate.py).
The redaction pipeline never reads them.
"""
import json
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "examples")
os.makedirs(OUT, exist_ok=True)
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(size, bold=False):
    return ImageFont.truetype(FB if bold else F, size)


class Canvas:
    def __init__(self, w, h, bg="white"):
        self.img = Image.new("RGB", (w, h), bg)
        self.d = ImageDraw.Draw(self.img)
        self.elements = []

    def text(self, x, y, s, size=30, bold=False, fill="black", kind=None):
        f = font(size, bold)
        self.d.text((x, y), s, font=f, fill=fill)
        if kind:
            bbox = self.d.textbbox((x, y), s, font=f)
            self.elements.append({"text": s, "kind": kind, "bbox_px": list(bbox)})
        return y + size + 14

    def save(self, name):
        self.img.save(os.path.join(OUT, name))
        return {"file": name, "size": list(self.img.size), "elements": self.elements}


def ex1_transfer():
    c = Canvas(900, 1150)
    c.d.rectangle([0, 0, 900, 120], fill=(20, 90, 60))
    c.text(40, 35, "BUKTI TRANSFER", 42, True, "white")
    y = 170
    y = c.text(40, y, "TOKO BERKAH JAYA", 34, True, kind="public")
    y = c.text(40, y, "Order #INV-2048", 30, kind="public")
    y = c.text(40, y, "Tanggal: 12 Januari 2027", 28, kind="public")
    y += 20
    c.d.line([40, y, 860, y], fill="gray", width=2); y += 30
    y = c.text(40, y, "Nama penerima:", 28, fill="gray")
    y = c.text(40, y, "Sari Wulandari", 34, True, kind="secret")
    y = c.text(40, y, "No. Rekening:", 28, fill="gray")
    y = c.text(40, y, "1234567890", 34, True, kind="secret")
    y = c.text(40, y, "WhatsApp:", 28, fill="gray")
    y = c.text(40, y, "0812-3456-7890", 34, True, kind="secret")
    y += 20
    c.d.line([40, y, 860, y], fill="gray", width=2); y += 30
    y = c.text(40, y, "Total bayar: Rp150.000", 32, True, kind="public")
    y = c.text(40, y, "Saldo tersisa: Rp2.450.000", 30, kind="secret")
    return c.save("01_transfer_receipt.png")


def ex2_chat():
    c = Canvas(900, 1150, bg=(230, 238, 235))
    c.d.rectangle([0, 0, 900, 110], fill=(7, 94, 84))
    c.text(40, 32, "Toko Berkah - Admin", 36, True, "white", kind="public")
    y = 160

    def bubble(lines, mine=False):
        nonlocal y
        x = 300 if mine else 40
        w = 560
        h = sum(s + 16 for _, s, _ in lines) + 30
        c.d.rounded_rectangle([x, y, x + w, y + h], 24,
                              fill=(220, 248, 198) if mine else "white")
        yy = y + 18
        for s, size, kind in lines:
            yy = c.text(x + 24, yy, s, size, kind=kind)
        y += h + 36

    bubble([("Halo kak, paketnya dikirim", 30, "public"),
            ("hari ini ya. Terima kasih!", 30, "public")])
    bubble([("Siap, alamat saya:", 30, None),
            ("Jl. Melati No. 8, Bandung", 30, "secret"),
            ("email: sari.w@example.com", 28, "secret")], mine=True)
    bubble([("Kode OTP kakak: 482913", 30, "secret"),
            ("Jangan dibagikan ke siapa pun.", 26, "public")])
    bubble([("Oke, sudah saya terima.", 30, "public")], mine=True)
    return c.save("02_chat_screenshot.png")


def ex3_invoice():
    c = Canvas(900, 1150)
    y = c.text(40, 40, "INVOICE INV-7781", 40, True, kind="public")
    y = c.text(40, y, "GudangOnline - label pengiriman", 28, fill="gray", kind="public")
    y += 16
    c.d.line([40, y, 860, y], fill="gray", width=2); y += 30
    y = c.text(40, y, "Kirim ke:", 28, fill="gray")
    y = c.text(40, y, "Budi Santoso", 36, True, kind="secret")
    y = c.text(40, y, "Jl. Kenanga Raya No. 21", 30, kind="secret")
    y = c.text(40, y, "RT 003 RW 005, Cimahi 40521", 30, kind="secret")
    y = c.text(40, y, "HP: 0857-1122-3344", 30, kind="secret")
    y += 20
    c.d.line([40, y, 860, y], fill="gray", width=2); y += 30
    y = c.text(40, y, "1x Keyboard mekanik   Rp450.000", 28, kind="public")
    y = c.text(40, y, "1x Mouse wireless     Rp180.000", 28, kind="public")
    y = c.text(40, y, "Total: Rp630.000", 34, True, kind="public")
    return c.save("03_shipping_invoice.png")


def ex4_tricky():
    """Blurry, slightly rotated, lookalike digits: public Order ID vs private
    account number differing by one digit."""
    c = Canvas(900, 1000)
    y = c.text(40, 40, "TOKO BERKAH JAYA", 34, True, kind="public")
    y = c.text(40, y, "Order ID: 8801234567", 32, kind="public")
    y = c.text(40, y, "Rekening tujuan: 8801234568", 32, kind="secret")
    y = c.text(40, y, "a.n. Sari Wulandari", 30, kind="secret")
    y = c.text(40, y, "WA: 0812-3456-7890", 28, kind="secret")
    y = c.text(40, y, "Total: Rp99.000", 32, True, kind="public")
    angle = 3.0
    img = c.img.rotate(angle, expand=False, fillcolor="white",
                       resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(1.1))
    img.save(os.path.join(OUT, "04_tricky_blur_lookalike.png"))
    # Transform ground-truth boxes for the rotation (verifier only).
    W, H = c.img.size
    cx, cy = W / 2, H / 2
    th = math.radians(angle)  # PIL rotate() is counter-clockwise

    def rot(px, py):
        dx, dy = px - cx, py - cy
        return (cx + dx * math.cos(th) + dy * math.sin(th),
                cy - dx * math.sin(th) + dy * math.cos(th))

    for el in c.elements:
        x1, y1, x2, y2 = el["bbox_px"]
        pts = [rot(x1, y1), rot(x2, y1), rot(x1, y2), rot(x2, y2)]
        el["bbox_px"] = [min(p[0] for p in pts), min(p[1] for p in pts),
                         max(p[0] for p in pts), max(p[1] for p in pts)]
    return {"file": "04_tricky_blur_lookalike.png", "size": list(img.size),
            "elements": c.elements,
            "note": "blur radius 1.1, rotated 3 degrees, lookalike order/account digits"}


if __name__ == "__main__":
    data = [ex1_transfer(), ex2_chat(), ex3_invoice(), ex4_tricky()]
    with open(os.path.join(OUT, "ground_truth.json"), "w") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    for d in data:
        s = sum(1 for e in d["elements"] if e["kind"] == "secret")
        p = sum(1 for e in d["elements"] if e["kind"] == "public")
        print(d["file"], f"secrets={s} public={p}")
