"""Transkriptteki tetik kelimelerini (ör. bir araba adı, bir lakap…) bulur ve kurgu zaman çizelgesinde görsel katmanlara çevirir.

Katman öğesi `{"dosya", "zaman", "sure", "iz"}` biçimindedir (tools.resolve.fcpxml_yaz `gorseller` ile aynı);
önizleme/Shorts hattı aynı listeyi ffmpeg overlay ile yakar.
"""
from __future__ import annotations

import re
from pathlib import Path

from tools.ortak import Kelime
from tools.sansur import normalize

BIRLESTIR_SN = 6.0     # aynı görsel tetiğin bu kadar yakın tekrarları tek görünüm olur
HARIC_TOLERANS = 0.5   # tetik_haric zamanına bu kadar yakın otomatik eşleşme atılır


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


def _ciz(t: dict, n: int | None, hedef: Path, boyut: tuple[int, int], dikey: bool) -> Path:
    from tools import katman  # geç içe aktarma: PNG çizimi ayrı modülde
    return katman.tetik_png(t, n, hedef, boyut, dikey)


def _yerlesim(parcalar: list[dict]) -> tuple[list[tuple[dict, float, float]], float]:
    """Her parça için (parça, çizelge başı, hız katı) ve toplam çizelge süresi; kurgu hattıyla aynı yuvarlama."""
    from tools.kanal import kanal
    from tools.kurgu import _mim_suresi
    t0, sonuc = 0.0, []
    for p in parcalar:
        kat = 2 if p.get("yavas") else 1
        sonuc.append((p, t0, kat))
        t0 += round(float(p["sure"]) * kat * 60) / 60
        if p.get("mim"):
            t0 += _mim_suresi(kanal().mimler / p["mim"])
    return sonuc, t0


def _kaynak_anlar(t: dict, videolar: set[str], seans: Path, elle, haric) -> list[tuple[str, float]]:
    from tools.kurgu import _kelimeler
    anlar = []
    for video in videolar:
        stem = Path(video).stem
        kel = [k for iz in t.get("izler", [0, 1]) for k in _kelimeler(seans, stem, iz)]
        dis = [h["zaman"] for h in haric if h["ad"] == t["ad"] and h["video"] == video]
        anlar += [(video, k.bas) for k in eslesen(kel, t["kaliplar"])
                  if all(abs(k.bas - z) > HARIC_TOLERANS for z in dis)]
    anlar += [(e["video"], float(e["zaman"])) for e in elle if e["ad"] == t["ad"]]
    return anlar


def katmanlar_kur(parcalar: list[dict], seans: Path, tetikler: list[dict], boyut: tuple[int, int],
                  gorsel_klasor: Path, dikey: bool = False, elle=(), haric=()) -> list[dict]:
    """Kurguya giren tetik anlarını çizelge zamanına taşır, PNG'lerini `gorsel_klasor`a yazar.
    Sayaç: kurgudaki söyleyişler ×1, ×2… sırayla; görünüm sonraki sayaçta kesilir. Görsel: 6 sn içindeki
    tekrarlar birleşir. Hiçbir görünüm çizelge sonunu aşmaz."""
    seans, gorsel_klasor = Path(seans), Path(gorsel_klasor)
    yerlesim, toplam = _yerlesim(parcalar)
    videolar = {p["video"] for p in parcalar}
    katmanlar = []
    for t in tetikler:
        if t.get("tur") not in ("sayac", "gorsel"):
            raise ValueError(f"Bilinmeyen tetik tur'u: {t.get('tur')!r} ({t.get('ad')})")
        zamanlar = []
        for video, an in _kaynak_anlar(t, videolar, seans, elle, haric):
            for p, t0, kat in yerlesim:
                bas = float(p["bas"])
                if p["video"] == video and bas <= an < bas + float(p["sure"]):
                    zamanlar.append(round(t0 + (an - bas) * kat, 3))
                    break
        zamanlar = sorted(set(zamanlar))
        sure = float(t.get("sure", 2.5))
        if t["tur"] == "sayac":
            for n, z in enumerate(zamanlar, 1):
                son = min(z + sure, zamanlar[n] if n < len(zamanlar) else toplam, toplam)
                hedef = _ciz(t, n, gorsel_klasor / f"{t['ad']}_{n:02d}.png", boyut, dikey)
                katmanlar.append({"dosya": Path(hedef), "zaman": z, "sure": round(son - z, 3), "iz": int(t["iz"])})
        else:
            gruplar: list[list[float]] = []
            for z in zamanlar:
                if gruplar and z - gruplar[-1][1] <= BIRLESTIR_SN:
                    gruplar[-1][1] = z
                else:
                    gruplar.append([z, z])
            if gruplar:
                hedef = Path(_ciz(t, None, gorsel_klasor / f"{t['ad']}.png", boyut, dikey))
                for a, b in gruplar:
                    katmanlar.append({"dosya": hedef, "zaman": a, "sure": round(min(b + sure, toplam) - a, 3),
                                      "iz": int(t["iz"])})
    return sorted(katmanlar, key=lambda k: (k["zaman"], k["iz"]))
