"""Tek komutluk akış: kayıttan aday önizlemesine (hazirla) ve kurgu planından videolara (uret).

Kullanım:
    python -m tools.akis hazirla <ad | seans klasörü> [--oyun <oyun>] [--kaynak <kayıt klasörü>]
    python -m tools.akis uret <seans> [--sadece derleme|shorts] [--resolve] [--sansursuz]

hazirla: kayıtları oyun profilinin klasöründen (kanal.json) kanalın seanslar/<tarih>_<ad>/ klasörüne taşır → transkript → analiz → araç tespiti → aday önizlemeleri.
Var olan bir seans klasörü verilirse taşıma atlanır (yarıda kalan akışı sürdürmek için).
uret: derleme + Shorts (tools.kurgu), istenirse DaVinci Resolve paketi (tools.resolve), kapaklar ve yayın metinleri
(tools.yayin). Seçenek verilmezse seans cevaplarına (tools.tercih) uyar.
Her adımın süresi <seans>/.arac/sureler.json'a eklenir; canlı yüzde: `python -m tools.ilerleme`. Klasör düzeni: tools/yollar.py.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from tools import ilerleme, tercih
from tools import yollar as Y
from tools.ortak import incele, json_oku, json_yaz, videolar
from tools.kanal import KanalHatasi, kanal
from tools.kanal import oyun as oyun_profili
from tools.seans import seans_olustur, steam_klasoru


def _transkript(s: Path) -> None:
    from tools.transkript import transkript_et
    transkript_et(s)


def _analiz_baslat(s: Path) -> subprocess.Popen:
    """Analizi ayrı süreçte başlatır: işlemciyi kullanır, transkript ekran kartını; ikisi birlikte yürür."""
    return subprocess.Popen([sys.executable, "-m", "tools.analiz", str(Path(s).resolve())],
                            cwd=Path(__file__).resolve().parents[1], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace")


def _analiz_bekle(surec: subprocess.Popen) -> None:
    hata = surec.communicate()[1]
    if surec.returncode:
        raise RuntimeError(f"Ses ve hareket analizi hata verdi:\n{hata[-3000:]}")


def _tespit(s: Path) -> None:
    from tools.tespit import tespit_et
    tespit_et(s)


def _bolumler(s: Path) -> None:
    from tools.bolumler import hazirla_bolumler
    sonuc = hazirla_bolumler(s)
    print(sonuc["paragraf"], "paragraf;", f"yedek aday listesi: {', '.join(sonuc['yedek'])}" if sonuc["yedek"] else "")


HAZIRLA = [("transkript", _transkript), ("tespit", _tespit), ("bolumler", _bolumler)]


def _sure_yaz(seans: Path, adim: str, sn: float) -> None:
    yol = Y.arac(Path(seans)) / "sureler.json"
    kayit = json_oku(yol) if yol.exists() else []
    birim = ilerleme.birim()  # işlenen videonun saniyesi: sonraki işin kalan süresi bundan tahmin edilir
    kayit.append({"adim": adim, "sn": round(sn, 1), "zaman": datetime.now().isoformat(timespec="seconds"),
                  **({"birim": round(birim, 1)} if birim else {})})
    json_yaz(yol, kayit)
    print(f"[{adim}] {sn / 60:.1f} dk", flush=True)


def _olc(seans: Path, adim: str, fn) -> None:
    ilerleme.adim(adim)
    t = time.perf_counter()
    fn(seans)
    _sure_yaz(seans, adim, time.perf_counter() - t)


def hazirla(hedef: str, oyun: str | None = None, kaynak: Path | None = None, kok: Path | None = None) -> Path:
    """`hedef` seans adı (kayıtları `kaynak`tan taşır) ya da var olan seans klasörü. Seans yolunu döner."""
    yol = Path(hedef)
    if (Y.kayitlar(yol)).is_dir():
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
    toplam = sum(incele(v).sure for v in videolar(Y.kayitlar(seans)))
    analiz = _analiz_baslat(seans)
    adimlar = [HAZIRLA[0], ("analiz", lambda s: _analiz_bekle(analiz)), *HAZIRLA[1:]]  # analizin yalnız kalanı beklenir
    try:
        with ilerleme.calis(seans, f"{seans.name} hazırlanıyor", [a for a, _ in adimlar], toplam):
            for adim, fn in adimlar:
                _olc(seans, adim, fn)
    finally:
        if analiz.poll() is None:
            analiz.kill()
    return seans


def _plan_suresi(seans: Path, sadece: str | None, shorts: list[str] | None) -> float:
    """Üretilecek videoların toplam saniyesi (kurgu.json)."""
    yol = Path(seans) / "kurgu.json"
    plan = json_oku(yol) if yol.exists() else {}
    sn = ilerleme.parca_sure(plan.get("derleme")) if sadece != "shorts" else 0.0
    if sadece != "derleme":
        sn += sum(ilerleme.parca_sure(s["parcalar"]) for s in plan.get("shorts") or []
                  if not shorts or s["ad"] in shorts)
    return sn


def _kurgu(s: Path, sadece: str | None, sansursuz: bool = False, shorts: list[str] | None = None,
           taslak: bool = False) -> list[Path]:
    from tools.kurgu import uret as kurgu_uret
    return kurgu_uret(s, sansursuz, sadece, shorts=shorts, taslak=taslak)


def _resolve(s: Path, sansursuz: bool = False) -> Path | str:
    from tools.resolve import paket_uret
    try:
        return paket_uret(s, sansursuz)
    except ValueError as e:  # araya giren mim klibi desteklenmiyor: kapak ve yayın adımını durdurmasın
        return f"UYARI: Resolve paketi atlandı: {e}"


def _srt(s: Path) -> None:
    from tools.altyazi_srt import ceviri_disa
    print(ceviri_disa(s))


def _yayin(s: Path, shorts: list[str] | None = None) -> None:
    from tools.yayin import kapak_uret, taslak_yaz
    for y in kapak_uret(s, shorts=shorts):
        print(y)
    print(taslak_yaz(s))


def uret(seans: Path, sadece: str | None = None, sansursuz: bool = False, shorts: list[str] | None = None,
         taslak: bool = False, resolve: bool | None = None) -> None:
    """Derleme ve/veya Shorts'u üretir; derleme de üretildiyse ve istendiyse Resolve paketini yazar; sonda
    kapaklar ve yükleme metni taslağı (tools.yayin). `sadece`/`resolve` verilmezse seans cevapları geçerli. `shorts`: yalnız bu Shorts (kapak da yalnız onlara);
    `taslak`: hızlı Short taslağı, kapak/yayın yok."""
    seans = Path(seans)
    if shorts or taslak:
        sadece = "shorts"
    cevap = tercih.oku(seans)
    if sadece is None and cevap["cikti"] != "hepsi":
        sadece = cevap["cikti"]
    if resolve is None:
        resolve = cevap["resolve"]
    ek = {"shorts": shorts, "taslak": taslak} if shorts or taslak else {}
    adim = f"kurgu{'_' + sadece if sadece else ''}{'_taslak' if taslak else ''}"
    isler = [(adim, lambda s: [print(p) for p in _kurgu(s, sadece, sansursuz, **ek)])]
    if not taslak:
        if resolve and sadece != "shorts":  # Resolve paketi derlemenin zaman çizelgesidir
            isler.append(("resolve", lambda s: print(_resolve(s, sansursuz))))
        if sadece != "derleme":  # Shorts'un .tr.srt'si ve İngilizce çeviri şablonu (tools.altyazi_srt)
            isler.append(("altyazi_srt", _srt))
        isler.append(("yayin", (lambda s: _yayin(s, shorts=shorts)) if shorts else _yayin))
    with ilerleme.calis(seans, f"{seans.name} {'taslağı' if taslak else 'videoları'} üretiliyor", [a for a, _ in isler],
                        _plan_suresi(seans, sadece, shorts)):
        for ad, fn in isler:
            _olc(seans, ad, fn)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    h = alt.add_parser("hazirla", help="kayıt → aday önizlemeleri")
    h.add_argument("hedef", help="yeni seans adı ya da var olan seans klasörü")
    h.add_argument("--oyun", help="kanal.json'daki oyun profili (varsayılan: varsayilan_oyun)")
    h.add_argument("--kaynak", type=Path)
    u = alt.add_parser("uret", help="kurgu.json → derleme, Shorts, kapaklar")
    u.add_argument("seans", type=Path)
    u.add_argument("--sadece", choices=["derleme", "shorts"])
    u.add_argument("--resolve", action="store_true", default=None, help="DaVinci Resolve paketini de yaz")
    u.add_argument("--sansursuz", action="store_true")
    u.add_argument("--short", action="append", dest="shorts", metavar="AD",
                   help="yalnız bu Short (tekrarlanabilir); derleme ve Resolve paketi üretilmez")
    u.add_argument("--taslak", action="store_true", help="Shorts 540x960 hızlı taslak (cikti/taslak/), kapak yok")
    a = ap.parse_args()
    if a.komut == "hazirla":
        print(hazirla(a.hedef, a.oyun, a.kaynak))
    else:
        uret(a.seans, a.sadece, a.sansursuz, a.shorts, a.taslak, a.resolve)
