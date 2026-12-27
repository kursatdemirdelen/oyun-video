"""Küfür sansürü: Türkçe normalize, sözlük eşleme, yıldızlama, bip filtresi."""
from __future__ import annotations

import re
from pathlib import Path

from tools.ortak import Kelime

ONEK_MIN = 4  # bu uzunluk ve üstündeki girdiler ekli halleri de yakalar


def normalize(s: str) -> str:
    s = s.replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"[^\w]", "", s)


def sozluk_oku(yol: Path | None = None) -> list[str]:
    """`yol` verilmezse kanalın sözlüğü (`<kanal>/malzeme/sansur.txt`)."""
    from tools.kanal import kanal
    satirlar = Path(yol or kanal().sozluk).read_text(encoding="utf-8").splitlines()
    return [normalize(s) for s in satirlar if s.strip() and not s.strip().startswith("#")]


def _eslesir(kelime: str, girdi: str) -> bool:
    return kelime == girdi or (len(girdi) >= ONEK_MIN and kelime.startswith(girdi))


def sansurlenecek(kelimeler: list[Kelime], sozluk: list[str]) -> list[Kelime]:
    return [k for k in kelimeler if any(_eslesir(normalize(k.metin), g) for g in sozluk)]


def yildizla(metin: str) -> str:
    return metin.strip()[:1] + "***"


def ifade_toplam(terimler: list[str], grup: int = 40) -> str:
    """ffmpeg ifadesinde terimlerin toplamı; ~90 terimden uzun düz zinciri ffmpeg kuramadığı için en çok `grup`'luk
    parantezli kümelerle (gerekirse iç içe)."""
    while len(terimler) > grup:
        terimler = ["(" + "+".join(terimler[i:i + grup]) + ")" for i in range(0, len(terimler), grup)]
    return "+".join(terimler)


def ifade_max(terimler: list[str]) -> str:
    """Terimlerin en büyüğü, dengeli ikili max() ağacıyla (iç içe derinlik log2 n)."""
    while len(terimler) > 1:
        terimler = [f"max({terimler[i]},{terimler[i + 1]})" if i + 1 < len(terimler) else terimler[i]
                    for i in range(0, len(terimler), 2)]
    return terimler[0]


def bip_filtresi(araliklar: list[tuple[float, float]], giris: str, cikis: str,
                 bipsiz: list[tuple[float, float]] = ()) -> str:
    """Aralıklarda giriş sesini susturur ve 1 kHz bip karıştırır (filter_complex parçası). `bipsiz`: yalnız susturulan
    aralıklar (küfrü bir ses efekti kapatıyor)."""
    bipli = [a for a in araliklar if a not in bipsiz]
    tum = list(araliklar) + [a for a in bipsiz if a not in araliklar]
    if not tum:
        return f"{giris}anull{cikis}"
    kosul = ifade_toplam([f"between(t,{a:g},{b:g})" for a, b in tum])
    etiket = cikis.strip("[]")
    if not bipli:
        return f"{giris}volume=enable='{kosul}':volume=0{cikis}"
    bkosul = ifade_toplam([f"between(t,{a:g},{b:g})" for a, b in bipli])
    return (f"{giris}volume=enable='{kosul}':volume=0[{etiket}_m];"
            f"aevalsrc='0.25*sin(2*PI*1000*t)*({bkosul})':s=48000:c=stereo[{etiket}_b];"
            f"[{etiket}_m][{etiket}_b]amix=inputs=2:duration=first:normalize=0{cikis}")
