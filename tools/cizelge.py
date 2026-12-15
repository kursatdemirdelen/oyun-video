"""Kurgu zaman çizelgesi: parçaların, araya giren mimin ve donmanın süresi, birleşik videodaki yeri."""
from __future__ import annotations

from pathlib import Path

from tools.kanal import kanal
from tools.ortak import incele

GORSEL_UZANTI = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
MIM_GORSEL_SN = 1.5
GECISLER = ("kes", "bulanik")  # parçadan sonraki kesim: sert ya da bulanık
BULANIK_SN = 0.18  # bulanık geçişte kesimin her iki yanında bulanıklaşan süre (toplam ~0,35 sn; video kısalmaz)


def short_suresi(short: dict) -> float:
    """Short'un çıkış süresi: parçalar (ağır çekim ×2) + varsa mimler."""
    sure = sum(float(p["sure"]) * (2 if p.get("yavas") else 1) for p in short["parcalar"])
    for p in short["parcalar"]:
        if p.get("mim") and (kanal().mimler / p["mim"]).exists():
            sure += parca_mim_suresi(p)
    return sure  # donma efektleri sayılmaz (planın efekt listesinde; uyarı için önemsiz)


def mim_suresi(mim: Path, kesit: list[float] | None = None) -> float:
    """Araya giren mim klibinin süresi; video mimde `kesit` [bas, son] verilirse yalnız o aralık."""
    if kesit:
        return round((float(kesit[1]) - float(kesit[0])) * 60) / 60
    return MIM_GORSEL_SN if mim.suffix.lower() in GORSEL_UZANTI else round(incele(mim).sure * 60) / 60


def parca_mim_suresi(p: dict) -> float:
    """Parçanın ardına giren mimin süresi (`mim_kesit` dahil); mim yoksa 0."""
    return mim_suresi(kanal().mimler / p["mim"], p.get("mim_kesit")) if p.get("mim") else 0.0


def mim_kesit_dogrula(p: dict) -> None:
    kesit, mim = p["mim_kesit"], kanal().mimler / p["mim"] if p.get("mim") else None
    if mim is None or mim.suffix.lower() in GORSEL_UZANTI:
        raise ValueError(f"mim_kesit yalnız video mimde kullanılır: {p}")
    if not isinstance(kesit, (list, tuple)) or len(kesit) != 2:
        raise ValueError(f"mim_kesit [bas, son] olmalı: {p}")
    bas, son = float(kesit[0]), float(kesit[1])
    if not 0 <= bas < son:
        raise ValueError(f"mim_kesit bas < son olmalı (bas ≥ 0): {p}")
    if son > incele(mim).sure + 0.05:
        raise ValueError(f"mim_kesit mim süresini aşıyor ({incele(mim).sure:.2f} sn): {p}")


def ek_suresi(p: dict) -> float:
    """Parçanın ardına giren kliplerin süresi: donmuş kare (`donma`) + mim."""
    ek = round(float(p["donma"]["sure"]) * 60) / 60 if p.get("donma") else 0.0
    return ek + parca_mim_suresi(p)


def bulanik_araliklari(parcalar: list[dict]) -> list[tuple[float, float]]:
    """Her parça için (baştan, sondan) bulanıklaşma süresi: `"gecis": "bulanik"` olan parçanın sonu ve sonraki
    parçanın başı bulanıklaşır. Son parçadan sonra kesim olmadığından onun `gecis`'i yok sayılır."""
    out = []
    for i, p in enumerate(parcalar):
        bas = BULANIK_SN if i > 0 and parcalar[i - 1].get("gecis") == "bulanik" else 0.0
        son = BULANIK_SN if i < len(parcalar) - 1 and p.get("gecis") == "bulanik" else 0.0
        out.append((bas, son))
    return out


def cizelge_yerlesimi(parcalar: list[dict]) -> tuple[list[tuple[dict, float, float]], float]:
    """Her parça için (parça, çizelge başı, hız katı) ve toplam çizelge süresi; kurgu hattıyla aynı yuvarlama."""
    t0, sonuc = 0.0, []
    for p in parcalar:
        kat = 2 if p.get("yavas") else 1
        sonuc.append((p, t0, kat))
        t0 += round(float(p["sure"]) * kat * 60) / 60 + ek_suresi(p)
    return sonuc, t0
