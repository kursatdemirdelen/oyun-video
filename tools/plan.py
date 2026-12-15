"""Kurgu planının (kurgu.json) denetimi, uyarıları ve derlemenin son parça listesi."""
from __future__ import annotations

from pathlib import Path

from tools import yollar as Y
from tools.cizelge import GECISLER, mim_kesit_dogrula, short_suresi
from tools.dikey import DUZENLER
from tools.efekt import dagit, donma_bol, efekt_uyarilari, efektleri_dogrula
from tools.kanal import kanal
from tools.kirpma import olu_kirp
from tools.klip import DIKEY
from tools.ortak import incele
from tools.stil import ust_yazi_satir_sayisi

YAVAS_MAX = 2
UST_YAZI_PUNTO, UST_YAZI_MAKS_SATIR, UST_YAZI_GENISLIK = 104, 3, 0.86  # 1080 genişlikte; satır genişliği oranı
SHORT_EN_KISA, SHORT_EN_UZUN, OLU_BOLGE = 5.0, 60.0, (30.0, 45.0)  # sn; ölü bölge: claude-youtube derlemesi


def _bolumler(plan: dict):
    yield "derleme", plan.get("derleme", [])
    for s in plan.get("shorts", []):
        yield f"short {s['ad']}", s["parcalar"]


def plan_dogrula(plan: dict, seans: Path) -> None:
    seans = Path(seans)
    for ad, parcalar in _bolumler(plan):
        if sum(1 for p in parcalar if p.get("yavas")) > YAVAS_MAX:
            raise ValueError(f"Ağır çekim sınırı: en fazla {YAVAS_MAX} ({ad})")
        for p in parcalar:
            if p["sure"] <= 0:
                raise ValueError(f"Parça süresi pozitif olmalı: {p}")
            video = Y.kayitlar(seans) / p["video"]
            if not video.exists():
                raise FileNotFoundError(f"Video yok: {video}")
            if p.get("gecis", "kes") not in GECISLER:
                raise ValueError(f"Parça gecis {p.get('gecis')!r} geçersiz ({', '.join(GECISLER)}): {p}")
            if p.get("mim") and not (kanal().mimler / p["mim"]).exists():
                raise FileNotFoundError(f"Mim yok: {kanal().mimler / p['mim']}")
            if p.get("mim_kesit") is not None:
                mim_kesit_dogrula(p)
            if p.get("muzik"):
                m = p["muzik"]["dosya"] if isinstance(p["muzik"], dict) else p["muzik"]
                if not (kanal().muzik / m).exists():
                    raise FileNotFoundError(f"Parça müziği yok: {kanal().muzik / m}")
    for muzik in [plan.get("muzik"), *(s.get("muzik") for s in plan.get("shorts", []))]:
        if muzik and not (kanal().muzik / muzik["dosya"]).exists():
            raise FileNotFoundError(f"Müzik yok: {kanal().muzik / muzik['dosya']}")
    adlar = [s["ad"] for s in plan.get("shorts", [])]
    if tekrar := sorted({a for a in adlar if adlar.count(a) > 1}):
        raise ValueError(f"Short adı tekrar ediyor: {', '.join(tekrar)} (her Short'un ad'ı benzersiz olmalı)")
    for s in plan.get("shorts", []):
        if s.get("ust_yazi") and ust_yazi_satir_sayisi(s["ust_yazi"], UST_YAZI_PUNTO,
                                                       DIKEY[0] * UST_YAZI_GENISLIK) > UST_YAZI_MAKS_SATIR:
            raise ValueError(f"ust_yazi {UST_YAZI_MAKS_SATIR} satıra sığmıyor (short {s['ad']}); kısalt")
        if s.get("duzen", "kes") not in DUZENLER:
            raise ValueError(f"Geçersiz duzen: {s['duzen']!r} (short {s['ad']}; geçerli: {', '.join(DUZENLER)})")
    if plan.get("efektler"):
        efektleri_dogrula(plan["efektler"], seans)
    sureler: dict[str, float] = {}  # videolar en sonda açılır: ucuz denetimler önce
    for _, parcalar in _bolumler(plan):
        for p in parcalar:
            if p["video"] not in sureler:
                sureler[p["video"]] = incele(Y.kayitlar(seans) / p["video"]).sure
            if p["bas"] + p["sure"] > sureler[p["video"]] + 0.1:
                raise ValueError(f"Parça kaydın sonunu aşıyor ({sureler[p['video']]:.2f} sn): {p}")


def plan_uyarilari(plan: dict, seans: Path) -> list[str]:
    """Üretimi durdurmayan uyarılar: Short süresi (30–45 sn ölü bölge, 60 sn üstü, 5 sn altı)."""
    uyarilar = []
    for s in plan.get("shorts", []):
        sure = short_suresi(s)
        if sure < SHORT_EN_KISA:
            uyarilar.append(f"Short {s['ad']}: {sure:.1f} sn, {SHORT_EN_KISA:.0f} sn'den kısa; izleyici ne olduğunu anlamadan biter")
        elif sure > SHORT_EN_UZUN:
            uyarilar.append(f"Short {s['ad']}: {sure:.1f} sn, {SHORT_EN_UZUN:.0f} sn'yi aşıyor; tamamlanma oranı düşer")
        elif OLU_BOLGE[0] < sure <= OLU_BOLGE[1]:
            uyarilar.append(f"Short {s['ad']}: {sure:.1f} sn, {OLU_BOLGE[0]:.0f}–{OLU_BOLGE[1]:.0f} sn ölü bölge; "
                            f"{OLU_BOLGE[0]:.0f} sn altına kısalt ya da {OLU_BOLGE[1]:.0f} sn üstüne uzat")
    for hedef in ("derleme", "shorts"):
        uyarilar += [f"efekt ({hedef}): {u}" for u in efekt_uyarilari(plan.get("efektler") or [], hedef)]
    return uyarilar


def derleme_parcalari(plan: dict, seans: Path) -> list[dict]:
    """Derlemenin son parça listesi: ölü kenarlar kırpılmış, donma anlarında bölünmüş. Derleme,
    Resolve paketi ve yayın taslağı aynı listeyi kullanır."""
    parcalar = [{"altyazi": False, **p} for p in plan.get("derleme") or []]  # uzun videoda altyazı istenirse açılır
    if plan.get("olu_kirp", True):
        parcalar = olu_kirp(parcalar, seans)
    parcalar = donma_bol(parcalar, plan.get("efektler"), "derleme")
    return dagit(parcalar, plan.get("efektler"), "derleme", seans)
