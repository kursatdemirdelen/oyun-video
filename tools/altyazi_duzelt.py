"""Shorts altyazısını elle düzeltme: ifadeleri düzenlenebilir metne döker, düzeltilen satırları duzeltme.json'a işler.

Kullanım:
    python -m tools.altyazi_duzelt disa <seans> [short adı ...]   → <seans>/altyazi_duzelt.txt
    python -m tools.altyazi_duzelt ice <seans>                    → <seans>/duzeltme.json (değişen satırlar)
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from tools import yollar as Y
from tools.altyazi import BOSLUK_SN
from tools.kelimeler import kelimeleri_oku
from tools.ortak import json_oku, json_yaz

DOSYA = "altyazi_duzelt.txt"
PAY = 0.01  # dosyadaki zamanlar 2 basamak: aralık kelimelerin orta noktasını kesin kapsasın
_SATIR = re.compile(r"^\[iz(\d) (\d+):(\d+\.\d+)-(\d+):(\d+\.\d+)\] ?(.*)$")
_PARCA = re.compile(r"^### parça .*\| (.+)$")


def _dk(t: float) -> str:
    return f"{int(t // 60):02d}:{t % 60:05.2f}"


def _ifadeler(seans: Path, stem: str, bas: float, son: float) -> list[tuple[int, float, float, str]]:
    """Parçadaki kelimeler; aynı izden ve aralıksız (BOSLUK_SN) gelenler bir ifade: (iz, bas, son, metin)."""
    kel = sorted((k for iz in (0, 1) for k in kelimeleri_oku(seans, stem, iz) if bas <= k.bas < son), key=lambda k: k.bas)
    gruplar: list[list] = []
    for k in kel:
        if gruplar and gruplar[-1][-1].iz == k.iz and k.bas - gruplar[-1][-1].son <= BOSLUK_SN:
            gruplar[-1].append(k)
        else:
            gruplar.append([k])
    return [(g[0].iz, g[0].bas, g[-1].son, " ".join(k.metin for k in g)) for g in gruplar]


def disa(seans: Path, adlar: list[str] | None = None) -> Path:
    """Seçilen (verilmezse tüm) Shorts'un altyazı ifadelerini <seans>/altyazi_duzelt.txt'ye yazar."""
    seans = Path(seans)
    plan = json_oku(seans / "kurgu.json")
    satirlar = ["# Yalnız köşeli parantezden SONRAKİ metni düzelt. Satırı silme; metni boşaltırsan o ifade kalkar.",
                "# iz0 = oyun/Discord sesi (arkadaşlar), iz1 = mikrofon. Zamanlar kayıttaki dakika:saniye.", ""]
    for s in plan.get("shorts", []):
        if adlar and s["ad"] not in adlar:
            continue
        satirlar.append(f"## {s['ad']}")
        for p in s["parcalar"]:
            stem = Path(p["video"]).stem
            bas, son = float(p["bas"]), float(p["bas"]) + float(p["sure"])
            satirlar.append(f"### parça {_dk(bas)} - {_dk(son)} | {stem}")
            satirlar += [f"[iz{iz} {_dk(b)}-{_dk(e)}] {m}" for iz, b, e, m in _ifadeler(seans, stem, bas, son)]
        satirlar.append("")
    yol = seans / DOSYA
    yol.write_text("\n".join(satirlar), encoding="utf-8")
    return yol


def ice(seans: Path) -> int:
    """altyazi_duzelt.txt'de metni değişen satırları duzeltme.json'a işler (aynı aralık varsa günceller).
    Döner: yazılan/güncellenen düzeltme sayısı."""
    seans = Path(seans)
    duz_yol = Y.arac(seans) / "duzeltme.json"
    duzeltmeler = json_oku(duz_yol) if duz_yol.exists() else []

    def anahtar(d):
        return d["iz"], round(d["bas"], 3), round(d["son"], 3), d.get("video")

    kayitli = {anahtar(d): i for i, d in enumerate(duzeltmeler)}
    stem, sayi, mevcut = None, 0, {}
    for satir in (seans / DOSYA).read_text(encoding="utf-8").splitlines():
        if m := _PARCA.match(satir):
            stem = m.group(1).strip()
            mevcut = {}
            continue
        m = _SATIR.match(satir)
        if not m or stem is None:
            continue
        iz = int(m.group(1))
        bas = int(m.group(2)) * 60 + float(m.group(3))
        son = int(m.group(4)) * 60 + float(m.group(5))
        metin = m.group(6).strip()
        if not mevcut:  # parçanın şu anki (önceki düzeltmeler uygulanmış) ifadeleri
            mevcut = {(i, _dk(b), _dk(e)): t for i, b, e, t in _ifadeler(seans, stem, bas - 3600, son + 3600)}
        d = {"iz": iz, "bas": round(bas - PAY, 3), "son": round(son + PAY, 3), "metin": metin, "video": stem}
        k = anahtar(d)
        simdiki = mevcut.get((iz, _dk(bas), _dk(son)))
        if simdiki == metin or (simdiki is None and k not in kayitli):
            continue  # değişmemiş ya da zaten uygulanmış
        if k in kayitli:
            if duzeltmeler[kayitli[k]]["metin"] == metin:
                continue
            duzeltmeler[kayitli[k]] = d
        else:
            kayitli[k] = len(duzeltmeler)
            duzeltmeler.append(d)
        sayi += 1
    if sayi:
        json_yaz(duz_yol, duzeltmeler)
    return sayi


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    d = alt.add_parser("disa")
    d.add_argument("seans", type=Path)
    d.add_argument("adlar", nargs="*")
    i = alt.add_parser("ice")
    i.add_argument("seans", type=Path)
    a = ap.parse_args()
    if a.komut == "disa":
        print(disa(a.seans, a.adlar or None))
    else:
        print(ice(a.seans), "düzeltme işlendi")
