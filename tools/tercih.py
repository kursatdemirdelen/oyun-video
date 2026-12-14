"""Seans başındaki soruların cevapları (`.arac/seans.json` → `"tercih"`); hazırlık ve üretim bunlara uyar.

Kullanım: python -m tools.tercih <seans> [--gece sohbet|karisik|surus] [--cikti hepsi|derleme|shorts]
          [--sira gece|en_iyi] [--edit sade|normal|bol] [--resolve evet|hayir] [--an "…"]...
Yalnız verilen cevap değişir; seçeneksiz çağrı geçerli cevapları yazdırır.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tools import yollar as Y
from tools.ortak import json_oku, json_yaz

SECENEKLER = {
    "gece": ("sohbet", "karisik", "surus"),
    "cikti": ("hepsi", "derleme", "shorts"),
    "sira": ("gece", "en_iyi"),
    "edit": ("sade", "normal", "bol"),
    "resolve": (True, False),
}
VARSAYILAN = {"gece": "karisik", "cikti": "hepsi", "sira": "gece", "edit": "normal", "resolve": False, "anlar": []}


def _yol(seans: Path) -> Path:
    return Y.arac(Path(seans)) / "seans.json"


def _veri(seans: Path) -> dict:
    return json_oku(_yol(seans)) if _yol(seans).exists() else {}


def oku(seans: Path) -> dict:
    """Seansın cevapları; verilmemiş olanlar varsayılan."""
    return {**VARSAYILAN, "anlar": [], **_veri(seans).get("tercih", {})}


def yaz(seans: Path, **cevaplar) -> dict:
    """Verilen cevapları kaydeder (None: dokunma), geçerli cevapların tamamını döner."""
    yeni = {k: v for k, v in cevaplar.items() if v is not None}
    for k, v in yeni.items():
        if k not in VARSAYILAN:
            raise ValueError(f"Bilinmeyen soru: {k} (geçerli: {', '.join(VARSAYILAN)})")
        if k in SECENEKLER and v not in SECENEKLER[k]:
            raise ValueError(f"{k}: {v!r} geçersiz (geçerli: {', '.join(map(str, SECENEKLER[k]))})")
    veri = _veri(seans)
    json_yaz(_yol(seans), {**veri, "tercih": {**veri.get("tercih", {}), **yeni}})
    return oku(seans)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Seans cevaplarını yazar ya da gösterir.")
    ap.add_argument("seans", type=Path)
    for soru in ("gece", "cikti", "sira", "edit"):
        ap.add_argument(f"--{soru}", choices=SECENEKLER[soru])
    ap.add_argument("--resolve", choices=["evet", "hayir"])
    ap.add_argument("--an", action="append", dest="anlar", metavar="ANLATIM", help="akılda kalan an (tekrarlanabilir)")
    a = ap.parse_args()
    if not a.seans.is_dir():
        sys.exit(f"Seans klasörü yok: {a.seans}")
    verilen = {k: v for k, v in vars(a).items() if k != "seans" and v is not None}
    if "resolve" in verilen:
        verilen["resolve"] = verilen["resolve"] == "evet"
    for k, v in (yaz(a.seans, **verilen) if verilen else oku(a.seans)).items():
        print(f"{k}: {v}")
