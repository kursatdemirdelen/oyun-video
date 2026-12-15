"""Seansın kelimeleri: transkript + elle düzeltmeler, temizlik, kelime arama."""
from __future__ import annotations

import re
from pathlib import Path

from tools import yollar as Y
from tools.ortak import Kelime, json_oku
from tools.sansur import normalize


def _duzelt(kelimeler: list[Kelime], duzeltmeler: list[dict]) -> list[Kelime]:
    """Aralıktaki (bas..son, kelimenin orta noktası) yanlış kelimeleri verilen metinle değiştirir;
    yeni kelimeler, silinenlerin kapladığı süreye eşit paylaştırılır."""
    for d in duzeltmeler:
        ic = [k for k in kelimeler if d["bas"] <= (k.bas + k.son) / 2 <= d["son"]]
        if not ic:
            continue
        yeni, t0, t1 = d["metin"].split(), ic[0].bas, ic[-1].son
        adim = (t1 - t0) / max(len(yeni), 1)
        degisen = [Kelime(m, round(t0 + i * adim, 3), round(t0 + (i + 1) * adim, 3), ic[0].iz)
                   for i, m in enumerate(yeni)]
        kelimeler = [k for k in kelimeler if k not in ic] + degisen
        kelimeler.sort(key=lambda k: k.bas)
    return kelimeler


def _temizle(kelimeler: list[Kelime]) -> list[Kelime]:
    """Whisper artıkları: sıfır süreli kelimeler (uydurma tekrarlar) atılır; ayrı gelen ek ("GLi", "'lerle")
    önceki kelimeye bağlanır."""
    sonuc: list[Kelime] = []
    for k in kelimeler:
        if k.son - k.bas < 0.01:
            continue
        if sonuc and k.metin[:1] in ("'", "’"):
            o = sonuc.pop()
            k = Kelime(o.metin + k.metin, o.bas, k.son, o.iz)
        sonuc.append(k)
    return sonuc


def goreli(kelimeler: list[Kelime], bas: float, sure: float) -> list[tuple[float, float]]:
    return [(round(max(k.bas - bas, 0), 3), round(min(k.son - bas, sure), 3))
            for k in kelimeler if k.son > bas and k.bas < bas + sure]


def _kok(metin: str) -> str:
    """Kesme işaretinden sonraki eki ve noktalamayı atar: "S13'ü" → "s13", "GLi'lerle" → "gli"."""
    return normalize(re.split(r"['’`]", metin, maxsplit=1)[0])


def eslesen(kelimeler: list[Kelime], kaliplar: list[str]) -> list[Kelime]:
    """Kalıplardan biriyle tam eşleşen kelimeler (çok kelimeli kalıpta ilk kelime), zaman sırasıyla."""
    kel = sorted(kelimeler, key=lambda k: k.bas)
    kokler = [_kok(k.metin) for k in kel]
    sonuc = []
    for i in range(len(kel)):
        for kalip in kaliplar:
            parca = [normalize(p) for p in kalip.split()]
            if kokler[i:i + len(parca)] == parca:
                sonuc.append(kel[i])
                break
    return sonuc


def kayit_kelimeleri(seans: Path, video: str, izler: tuple[int, ...] = (0, 1)) -> list[Kelime]:
    """Kaydın ham transkripti (düzeltmesiz), iz sırasıyla."""
    yollar = [Y.arac(Path(seans)) / f"{Path(video).stem}.iz{iz}.kelimeler.json" for iz in izler]
    return [Kelime(**d) for p in yollar if p.exists() for d in json_oku(p)]


def kelimeleri_oku(seans: Path, stem: str, iz: int) -> list[Kelime]:
    """Bir izin kelimeleri: elle düzeltmeler (`duzeltme.json`: [{"iz", "bas", "son", "metin", "video"?}]) işlenmiş,
    Whisper artıkları temizlenmiş."""
    kel = kayit_kelimeleri(seans, f"{stem}.mp4", (iz,))
    duz = Y.arac(Path(seans)) / "duzeltme.json"
    if kel and duz.exists():
        kel = _duzelt(kel, [d for d in json_oku(duz) if d["iz"] == iz and d.get("video", stem) == stem])
    return _temizle(kel)
