"""Sıkı kurgu: derleme parçalarının ölü kenarlarını kırpma ve Shorts için açılış fragmanı seçme.

Veri: analiz/<stem>.ozellik.json (0.5 sn'lik pencerelerde ses ve hareket) ve kelime dosyaları. Veri yoksa
parçalar olduğu gibi kalır.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.ortak import json_oku

KENAR_MAX = 1.5      # kenar başına en çok kırpılan sn
KONUSMA_PAY = 0.3    # ilk kelimeden önce / son kelimeden sonra bırakılan sn
EN_KISA = 1.0        # kırpma sonrası parça en az bu kadar kalır
FRAGMAN_SN = 1.2
FRAGMAN_DISI = 3.0   # Short'un ilk bu kadar sn'si fragman için aranmaz (zaten görülüyor)


def _ozellik(seans: Path, video: str) -> dict | None:
    p = Y.arac(Path(seans)) / f"{Path(video).stem}.ozellik.json"
    return json_oku(p) if p.exists() else None


def _konusmalar(seans: Path, video: str) -> list[tuple[float, float]]:
    from tools.kurgu import _kelimeler
    stem = Path(video).stem
    return [(k.bas, k.son) for iz in (0, 1) for k in _kelimeler(Path(seans), stem, iz)]


def _kenar(t0: float, yon: int, sinir: int, adim: float, olu) -> int:
    """`t0`dan `yon` yönünde art arda ölü pencere sayısı (en çok `sinir`)."""
    n = 0
    while n < sinir and olu(t0 + yon * n * adim if yon > 0 else t0 - (n + 1) * adim):
        n += 1
    return n


def olu_kirp(parcalar: list[dict], seans: Path) -> list[dict]:
    """Parçaların başında/sonunda konuşmasız ve durgun (hareket 25. persentilin altında) pencereleri kırpar.
    Kenar başına en çok KENAR_MAX sn; konuşmadan önce/sonra KONUSMA_PAY sn kalır. Girdiyi değiştirmez."""
    sonuc, onbellek = [], {}
    for p in parcalar:
        v = p["video"]
        if v not in onbellek:
            oz = _ozellik(seans, v)
            onbellek[v] = (oz, _konusmalar(seans, v)) if oz and oz.get("motion") else (None, [])
        oz, kon = onbellek[v]
        if oz is None:
            sonuc.append(p)
            continue
        adim, mot = float(oz["adim"]), np.asarray(oz["motion"], float)
        esik, orta = np.percentile(mot, 25), np.median(mot)

        def olu(t: float) -> bool:
            i = int(t / adim + 1e-6)
            if i < 0 or i >= len(mot) or not (mot[i] <= esik and mot[i] < orta):
                return False
            return not any(b < t + adim and e > t for b, e in kon)

        bas, sure = float(p["bas"]), float(p["sure"])
        son = bas + sure
        sinir = int(KENAR_MAX / adim + 1e-6)
        nb, ns = _kenar(bas, 1, sinir, adim, olu), _kenar(son, -1, sinir, adim, olu)
        ici = [(b, e) for b, e in kon if e > bas and b < son]
        if ici:
            nb = min(nb, max(0, math.floor((min(b for b, _ in ici) - KONUSMA_PAY - bas) / adim + 1e-6)))
            ns = min(ns, max(0, math.floor((son - max(e for _, e in ici) - KONUSMA_PAY) / adim + 1e-6)))
        while (nb or ns) and sure - (nb + ns) * adim < EN_KISA:
            if ns >= nb:
                ns -= 1
            else:
                nb -= 1
        sonuc.append({**p, "bas": bas + nb * adim, "sure": sure - (nb + ns) * adim})
    return sonuc


def fragman_sec(parcalar: list[dict], seans: Path) -> dict | None:
    """Short'un ilk FRAGMAN_DISI sn'si dışındaki en yüksek sesli pencerenin çevresinden FRAGMAN_SN'lik,
    altyazısız ve vuruşa hizalanmayan bir parça. Veri yoksa None."""
    en, t = None, 0.0
    for p in parcalar:
        bas, sure = float(p["bas"]), float(p["sure"])
        kat = 2 if p.get("yavas") else 1
        oz = _ozellik(seans, p["video"])
        if oz and oz.get("loud"):
            adim = float(oz["adim"])
            loud = np.asarray(oz["loud"], float)
            if oz.get("mik_loud"):
                mik = np.asarray(oz["mik_loud"], float)[:len(loud)]
                loud = np.maximum(loud[:len(mik)], mik)
            for i in range(int(bas / adim), min(len(loud), math.ceil((bas + sure) / adim))):
                orta = (i + 0.5) * adim
                if not bas <= orta < bas + sure or t + (orta - bas) * kat < FRAGMAN_DISI:
                    continue
                if en is None or loud[i] > en[0]:
                    en = (loud[i], p, orta)
        t += sure * kat
    if en is None:
        return None
    _, p, orta = en
    bas, son = float(p["bas"]), float(p["bas"]) + float(p["sure"])
    sure = min(FRAGMAN_SN, son - bas)
    f_bas = min(max(orta - FRAGMAN_SN / 2, bas), son - sure)
    return {"video": p["video"], "bas": round(f_bas, 3), "sure": sure, "yavas": False, "altyazi": False,
            "mim": None, "hizala": False, "fragman": True}
