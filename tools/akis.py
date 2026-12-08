"""Tek komutluk akış: kayıttan aday önizlemesine (hazirla) ve kurgu planından videolara (uret).

Kullanım:
    python -m tools.akis hazirla <ad | seans klasörü> [--oyun <oyun>] [--kaynak <kayıt klasörü>]
    python -m tools.akis uret <seans> [--sadece derleme|shorts] [--sansursuz]

hazirla: kayıtları oyun profilinin klasöründen (kanal.json) kanalın seanslar/<tarih>_<ad>/ klasörüne taşır → transkript → analiz → araç tespiti → aday önizlemeleri.
Var olan bir seans klasörü verilirse taşıma atlanır (yarıda kalan akışı sürdürmek için).
uret: derleme + Shorts (tools.kurgu), DaVinci Resolve paketi (tools.resolve), kapaklar ve yayin_taslak.md
(tools.yayin).
Her adımın süresi <seans>/sureler.json'a eklenir.
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path

from tools.ortak import json_oku, json_yaz
from tools.kanal import KanalHatasi, kanal
from tools.kanal import oyun as oyun_profili
from tools.seans import seans_olustur, steam_klasoru


def _transkript(s: Path) -> None:
    from tools.transkript import transkript_et
    transkript_et(s)


def _analiz(s: Path) -> None:
    from tools.analiz import analiz_et
    analiz_et(s)


def _tespit(s: Path) -> None:
    from tools.tespit import tespit_et
    tespit_et(s)


def _adaylar(s: Path) -> None:
    from tools.adaylar import adaylari_bul, onizleme_uret
    bulunan = adaylari_bul(s)
    print(onizleme_uret(s, bulunan), len(bulunan), "aday")


HAZIRLA = [("transkript", _transkript), ("analiz", _analiz), ("tespit", _tespit), ("adaylar", _adaylar)]


def _sure_yaz(seans: Path, adim: str, sn: float) -> None:
    yol = Path(seans) / "sureler.json"
    kayit = json_oku(yol) if yol.exists() else []
    kayit.append({"adim": adim, "sn": round(sn, 1), "zaman": datetime.now().isoformat(timespec="seconds")})
    json_yaz(yol, kayit)
    print(f"[{adim}] {sn / 60:.1f} dk", flush=True)


def _olc(seans: Path, adim: str, fn) -> None:
    t = time.perf_counter()
    fn(seans)
    _sure_yaz(seans, adim, time.perf_counter() - t)


def hazirla(hedef: str, oyun: str | None = None, kaynak: Path | None = None, kok: Path | None = None) -> Path:
    """`hedef` seans adı (kayıtları `kaynak`tan taşır) ya da var olan seans klasörü. Seans yolunu döner."""
    yol = Path(hedef)
    if (yol / "kayitlar").is_dir():
        seans = yol
    else:
        t = time.perf_counter()
        ad = oyun or kanal().varsayilan_oyun
        o = oyun_profili(ad)
        kaynak = kaynak or o.klasor
        if kaynak is None:
            raise KanalHatasi(f"kanal.json: 'oyunlar.{ad}.klasor' (kayıt klasörü) yok; --kaynak ver ya da ayara ekle")
        seans = seans_olustur(hedef, Path(kaynak), steam=steam_klasoru(o), kok=kok, oyun=ad)
        _sure_yaz(seans, "seans", time.perf_counter() - t)
    for adim, fn in HAZIRLA:
        _olc(seans, adim, fn)
    return seans


def _kurgu(s: Path, sadece: str | None, sansursuz: bool = False) -> list[Path]:
    from tools.kurgu import uret as kurgu_uret
    return kurgu_uret(s, sansursuz, sadece)


def _resolve(s: Path, sansursuz: bool = False) -> Path:
    from tools.resolve import paket_uret
    return paket_uret(s, sansursuz)


def _yayin(s: Path) -> None:
    from tools.yayin import kapak_uret, taslak_yaz
    for y in kapak_uret(s):
        print(y)
    print(taslak_yaz(s))


def uret(seans: Path, sadece: str | None = None, sansursuz: bool = False) -> None:
    """Derleme ve/veya Shorts'u üretir; derleme de üretildiyse Resolve paketini yazar; sonda kapaklar ve
    yükleme metni taslağı (tools.yayin)."""
    seans = Path(seans)
    _olc(seans, f"kurgu{'_' + sadece if sadece else ''}",
         lambda s: [print(p) for p in _kurgu(s, sadece, sansursuz)])
    if sadece != "shorts":  # Resolve paketi derlemenin zaman çizelgesidir
        _olc(seans, "resolve", lambda s: print(_resolve(s, sansursuz)))
    _olc(seans, "yayin", _yayin)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    h = alt.add_parser("hazirla", help="kayıt → aday önizlemeleri")
    h.add_argument("hedef", help="yeni seans adı ya da var olan seans klasörü")
    h.add_argument("--oyun", help="kanal.json'daki oyun profili (varsayılan: varsayilan_oyun)")
    h.add_argument("--kaynak", type=Path)
    u = alt.add_parser("uret", help="kurgu.json → derleme, Shorts, Resolve paketi")
    u.add_argument("seans", type=Path)
    u.add_argument("--sadece", choices=["derleme", "shorts"])
    u.add_argument("--sansursuz", action="store_true")
    a = ap.parse_args()
    if a.komut == "hazirla":
        print(hazirla(a.hedef, a.oyun, a.kaynak))
    else:
        uret(a.seans, a.sadece, a.sansursuz)
