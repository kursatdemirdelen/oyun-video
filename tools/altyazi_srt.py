"""Uzun video ve Shorts için ayrı altyazı dosyaları (YouTube'a yüklenir): Türkçe `.tr.srt` ve İngilizce `.en.srt`.

Çeviriyi araç yapmaz: `disa` zamanlı Türkçe satırları <seans>/altyazi_en.txt şablonuna yazar, `EN:` satırlarını
Claude (ya da kullanıcı) doldurur, `ice` İngilizce `.srt`'yi yazar. Boş bırakılan satır Türkçe kalır.

Kullanım:
    python -m tools.altyazi_srt disa <seans>   → 3 - Yükle/.../<ad>.tr.srt + <seans>/altyazi_en.txt
    python -m tools.altyazi_srt ice <seans>    → 3 - Yükle/.../<ad>.en.srt
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from tools import yollar as Y
from tools.altyazi_duzelt import _ifadeler
from tools.efekt import donma_bol
from tools.cizelge import ek_suresi
from tools.kurgu import MARKA_VARSAYILAN
from tools.marka_video import GIRIS_SN
from tools.ortak import Kelime, json_oku
from tools.plan import derleme_parcalari
from tools.yollar import dosya_adi
from tools.sansur import sansurlenecek, sozluk_oku, yildizla

SABLON = "altyazi_en.txt"
_BASLIK = re.compile(r"^## (.+)$")
_TR = re.compile(r"^TR: (.*)$")
_EN = re.compile(r"^EN: ?(.*)$")


def _sansurle(metin: str, sozluk: list[str]) -> str:
    kel = [Kelime(w, 0.0, 0.0, 0) for w in metin.split()]
    kotu = {id(k) for k in sansurlenecek(kel, sozluk)}
    return " ".join(yildizla(k.metin) if id(k) in kotu else k.metin for k in kel)


def short_ifadeleri(seans: Path, short: dict, sozluk: list[str] | None = None,
                    efektler: list | None = None) -> list[tuple[float, float, str]]:
    """Short'un çıkış zaman çizgisinde altyazı ifadeleri: (bas, son, metin). Ağır çekim ×2, mim ve donma
    (`efektler`) süresi sayılır; altyazısız parça atlanır."""
    seans = Path(seans)
    parcalar = donma_bol(list(short["parcalar"]), efektler, "shorts")
    t0, sonuc = 0.0, []
    for p in parcalar:
        bas, sure = float(p["bas"]), float(p["sure"])
        kat = 2 if p.get("yavas") else 1
        if p.get("altyazi", True):
            for _, b, e, m in _ifadeler(seans, Path(p["video"]).stem, bas, bas + sure):
                m = _sansurle(m, sozluk) if sozluk else m
                sonuc.append((t0 + (max(b, bas) - bas) * kat, t0 + (min(e, bas + sure) - bas) * kat, m))
        t0 += round(sure * kat * 60) / 60 + ek_suresi(p)
    return sonuc


def _srt_zaman(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt_metni(ifadeler: list[tuple[float, float, str]]) -> str:
    return "\n".join(f"{i}\n{_srt_zaman(b)} --> {_srt_zaman(e)}\n{m}\n" for i, (b, e, m) in enumerate(ifadeler, 1))


def _sozluk() -> list[str] | None:
    try:
        return sozluk_oku()
    except FileNotFoundError:
        return None


def _ceviriler(yol: Path) -> dict[tuple[str, str], str]:
    """Şablondaki dolu çeviriler: (short adı, Türkçe metin) → İngilizce."""
    if not yol.exists():
        return {}
    sonuc, ad, tr = {}, None, None
    for satir in yol.read_text(encoding="utf-8").splitlines():
        if m := _BASLIK.match(satir):
            ad = m.group(1).strip()
        elif m := _TR.match(satir):
            tr = m.group(1)
        elif (m := _EN.match(satir)) and ad and tr is not None:
            if m.group(1).strip():
                sonuc[(ad, tr)] = m.group(1).strip()
            tr = None
    return sonuc


def uzun_ifadeleri(seans: Path, plan: dict, sozluk: list[str] | None = None) -> list[tuple[float, float, str]]:
    """Uzun videonun altyazı ifadeleri (kanal girişi dahil zaman). Videoya altyazı yakılmasa da .srt'ye girer."""
    parcalar = [{**p, "altyazi": True} for p in derleme_parcalari(plan, seans)]
    t0 = GIRIS_SN if plan.get("giris", MARKA_VARSAYILAN) else 0.0
    return [(t0 + b, t0 + e, m) for b, e, m in short_ifadeleri(seans, {"parcalar": parcalar}, sozluk)]


def _videolar(seans: Path):
    """Altyazısı yazılacak videolar: (şablon başlığı, klasör, dosya adı, ifadeler). Uzun video ve her Short."""
    plan, sozluk = json_oku(seans / "kurgu.json"), _sozluk()
    if plan.get("derleme"):
        yield Y.UZUN, Y.uzun(seans), dosya_adi(plan["baslik"]), uzun_ifadeleri(seans, plan, sozluk)
    for s in plan.get("shorts", []):
        yield s["ad"], Y.short(seans, s["ad"]), s["ad"], short_ifadeleri(seans, s, sozluk, efektler=plan.get("efektler"))


def ceviri_disa(seans: Path) -> Path:
    """Her video için `.tr.srt` yazar; çeviri şablonunu (var olan çevirileri koruyarak) yeniden yazar."""
    seans = Path(seans)
    yol = seans / SABLON
    eski = _ceviriler(yol)
    satirlar = ["# Her EN: satırına İngilizce çeviriyi yaz (kısa, konuşma dili, argo karşılığıyla).",
                "# Boş bırakılan satır İngilizce altyazıda Türkçe kalır. TR: satırlarını değiştirme.", ""]
    for ad, klasor, dosya, ifadeler in _videolar(seans):
        klasor.mkdir(parents=True, exist_ok=True)
        (klasor / f"{dosya}.tr.srt").write_text(srt_metni(ifadeler), encoding="utf-8")
        satirlar.append(f"## {ad}")
        for i, (b, e, m) in enumerate(ifadeler, 1):
            satirlar += [f"[{i} {b:.2f}-{e:.2f}]", f"TR: {m}", f"EN: {eski.get((ad, m), '')}", ""]
    yol.write_text("\n".join(satirlar), encoding="utf-8")
    return yol


def ceviri_ice(seans: Path) -> int:
    """Şablondaki çevirilerle `.en.srt` yazar; en az bir satırı çevrilmiş video sayısını döner."""
    seans = Path(seans)
    ceviri = _ceviriler(seans / SABLON)
    yazilan = 0
    for ad, klasor, dosya, ifadeler in _videolar(seans):
        if not any((ad, m) in ceviri for _, _, m in ifadeler):
            continue
        en = [(b, e, ceviri.get((ad, m), m)) for b, e, m in ifadeler]
        klasor.mkdir(parents=True, exist_ok=True)
        (klasor / f"{dosya}.en.srt").write_text(srt_metni(en), encoding="utf-8")
        yazilan += 1
    return yazilan


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="TR/EN .srt altyazı dosyaları")
    ap.add_argument("komut", choices=["disa", "ice"])
    ap.add_argument("seans", type=Path)
    a = ap.parse_args()
    if a.komut == "disa":
        print(ceviri_disa(a.seans))
    else:
        print(f"{ceviri_ice(a.seans)} video için .en.srt yazıldı")
