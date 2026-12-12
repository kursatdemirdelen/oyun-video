"""İlerleme göstergesi: uzun işler (`akis hazirla` / `uret`) yüzdeyi `<seans>/.arac/ilerleme.json`'a yazar, bu modül
terminalde canlı gösterir.

Kullanım:
    python -m tools.ilerleme [<seans>]     # seans verilmezse kanalın en son işi; iş bitince kapanır

Yazan taraf: `calis` işi açar, `adim` sıradaki adıma geçer, `sirala` adım içindeki döngüyü sayar, `pencereler` bir
adımı alt işlere (derleme, her Short) böler. Açık iş yokken hepsi etkisizdir; adımlar tek başına da çalışır.
Adımların ağırlığı ve kalan süre önceki işlerin `sureler.json` kayıtlarından öğrenilir: `birim`, işlenen videonun
saniyesi; `sn / birim` adımın hızı.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from tools import yollar as Y

# Geçmiş yokken 1 sn video başına işlem süresi (RTX 3070; öğrenilince kullanılmaz)
HIZ = {"transkript": 0.15, "analiz": 0.14, "tespit": 0.1, "kurgu": 2.5, "kurgu_derleme": 1.7, "kurgu_shorts": 3.0,
       "kurgu_shorts_taslak": 1.5}
SABIT = {"bolumler": 1.0, "resolve": 20.0, "altyazi_srt": 1.0, "yayin": 15.0}  # video süresine bağlı olmayanlar (sn)
ADLAR = {"transkript": "Transkript", "analiz": "Ses ve hareket analizi", "tespit": "Araç tespiti",
         "bolumler": "Konuşma paragrafları", "kurgu": "Uzun video ve Shorts", "kurgu_derleme": "Uzun video",
         "kurgu_shorts": "Shorts", "kurgu_shorts_taslak": "Short taslakları", "resolve": "Resolve paketi",
         "altyazi_srt": "Altyazı dosyaları", "yayin": "Kapak ve yayın metni"}
NABIZ_SN = 2.0  # çalışan iş dosyayı bu aralıkla tazeler
OLU_SN = 30.0  # bu kadar tazelenmeyen iş yarıda kesilmiştir
PARCA_PAYI = 0.75  # render'da parçaların payı; kalanı birleştirme ve son kodlama

_is: "_Is | None" = None


def hizlar(seanslar: Path, son: int = 5) -> dict[str, float]:
    """Adım → 1 sn video başına işlem süresi: bütün seansların `birim`li son `son` kaydının ortancası."""
    kayit: dict[str, list[tuple[str, float]]] = {}
    for yol in Path(seanslar).glob(f"*/{Y.ARAC}/sureler.json"):
        try:
            for k in json.loads(yol.read_text(encoding="utf-8")):
                if k.get("birim"):
                    kayit.setdefault(k["adim"], []).append((k["zaman"], k["sn"] / k["birim"]))
        except (OSError, ValueError):
            continue
    return {a: statistics.median(h for _, h in sorted(v)[-son:]) for a, v in kayit.items()}


class _Is:
    def __init__(self, seans: Path, baslik: str, adimlar: list[str], birim: float):
        self.yol = Y.arac(seans) / "ilerleme.json"
        self.birim = birim
        hiz = {**HIZ, **hizlar(Path(seans).parent)}
        self.veri = {"baslik": baslik, "durum": "calisiyor", "bas": time.time(), "adim": -1, "adim_bas": time.time(),
                     "oran": 0.0, "hedef": 1.0, "not": "",
                     "adimlar": [{"ad": a, "beklenen": max(SABIT[a] if a in SABIT else hiz.get(a, 0.1) * birim, 0.5)}
                                 for a in adimlar]}
        self.pencere = (0.0, 1.0)
        self.kilit = threading.Lock()
        self.dur = threading.Event()

    def yaz(self, **degisen) -> None:
        """Dosyayı tek hamlede yeniler; izleyici o an okuyorsa Windows reddeder, sonraki nabız yazar."""
        with self.kilit:
            self.veri.update(degisen, nabiz=time.time())
            gecici = self.yol.with_suffix(".tmp")
            try:
                gecici.parent.mkdir(parents=True, exist_ok=True)
                gecici.write_text(json.dumps(self.veri, ensure_ascii=False), encoding="utf-8")
                os.replace(gecici, self.yol)
            except OSError:
                pass

    def nabiz(self) -> None:
        while not self.dur.wait(NABIZ_SN):
            self.yaz()


@contextmanager
def calis(seans: Path, baslik: str, adimlar: list[str], birim: float = 0.0):
    """İşi açar; blok bitince `bitti`, hata çıkarsa `hata` yazar. `birim`: işlenecek videonun saniyesi."""
    global _is
    _is = i = _Is(Path(seans), baslik, adimlar, birim)
    i.yaz()
    threading.Thread(target=i.nabiz, daemon=True).start()
    durum = "hata"
    try:
        yield
        durum = "bitti"
    finally:
        i.dur.set()
        i.yaz(durum=durum, bit=time.time())
        _is = None


def birim() -> float:
    return _is.birim if _is else 0.0


def adim(ad: str) -> None:
    """Listedeki `ad` adımına geçer."""
    adlar = [a["ad"] for a in _is.veri["adimlar"]] if _is else []
    if ad in adlar:
        _is.pencere = (0.0, 1.0)
        _is.yaz(adim=adlar.index(ad), adim_bas=time.time(), oran=0.0, hedef=1.0, **{"not": ""})


def sirala(ogeler, agirlik=None, ad: str = "", pay: float = 1.0):
    """Öğeleri verir, aradaki ilerlemeyi yazar. `agirlik(öğe)` göreli iş miktarı (yoksa eşit); `pay`: içinde
    bulunulan dilimin ne kadarı bu döngü."""
    if _is is None:
        yield from ogeler
        return
    ogeler = list(ogeler)
    ag = [max(float(agirlik(o)), 1e-6) if agirlik else 1.0 for o in ogeler]
    a, b = _is.pencere
    on, toplam, biten = _is.veri["not"], sum(ag), 0.0
    for n, (o, g) in enumerate(zip(ogeler, ag), 1):
        bas = a + (b - a) * pay * biten / toplam
        biten += g
        _is.yaz(oran=bas, hedef=a + (b - a) * pay * biten / toplam,
                **{"not": " · ".join(x for x in (on, f"{n}/{len(ogeler)} {ad}".strip()) if x)})
        yield o
    _is.yaz(oran=a + (b - a) * pay, hedef=b, **{"not": on})


def pencereler(agirliklar: list[tuple[str, float]]):
    """Adımı alt işlere böler. Döner: `gec(sira)`, o alt işin dilimini açar (içindeki `sirala` ona sığar)."""
    toplam = sum(g for _, g in agirliklar) or 1.0

    def gec(sira: int) -> None:
        if _is is None:
            return
        a = sum(g for _, g in agirliklar[:sira]) / toplam
        _is.pencere = (a, a + agirliklar[sira][1] / toplam)
        _is.yaz(oran=a, hedef=_is.pencere[1], **{"not": agirliklar[sira][0]})
    return gec


def parca_sure(parcalar: list[dict] | None) -> float:
    """Kurgu parçalarının videodaki toplam süresi (ağır çekim iki kat)."""
    return sum(float(p["sure"]) * (2 if p.get("yavas") else 1) for p in parcalar or [])


def hesapla(v: dict, simdi: float) -> tuple[float, float, float]:
    """(toplam oran, kalan sn, adım oranı). Bildirimler arasında adım beklenen hızla ilerler ama sıradaki bildirimin
    yerini (`hedef`) geçmez; kalan süre ilerledikçe işin gerçek hızına kayar."""
    if v["durum"] == "bitti":
        return 1.0, 0.0, 1.0
    if v["adim"] < 0:
        return 0.0, sum(a["beklenen"] for a in v["adimlar"]), 0.0
    bek = [a["beklenen"] for a in v["adimlar"]]
    n, gecen = v["adim"], max(simdi - v["adim_bas"], 0.0)
    oran = min(max(v["oran"], gecen / bek[n]), v["oran"] + (v["hedef"] - v["oran"]) * 0.97)
    oran = min(max(oran, 0.0), 0.99)
    olculen = gecen / oran if oran > 0 else bek[n]  # bu hızla adımın toplam süresi
    toplam_sn = bek[n] * (1 - oran) + olculen * oran
    biten, sonra = sum(bek[:n]), sum(bek[n + 1:])
    return (biten + bek[n] * oran) / sum(bek), toplam_sn * (1 - oran) + sonra, oran


def sure_yaz(sn: float) -> str:
    if sn < 60:
        return "1 dk'dan az"
    dk = round(sn / 60)
    return f"{dk} dk" if dk < 60 else f"{dk // 60} sa {dk % 60} dk"


def ciz(v: dict, simdi: float, genislik: int = 24) -> list[str]:
    """Ekrana basılacak satırlar (renksiz)."""
    olu = v["durum"] == "calisiyor" and simdi - v.get("nabiz", simdi) > OLU_SN
    if olu:
        simdi = v["nabiz"]
    toplam, kalan, oran = hesapla(v, simdi)
    dolu = int(genislik * toplam)
    gecen = v.get("bit", simdi) - v["bas"]
    if v["durum"] == "bitti":
        son = f"bitti, {sure_yaz(gecen)} sürdü"
    elif v["durum"] == "hata":
        son = "HATA: iş durdu"
    elif olu:
        son = "yarıda kesildi"
    else:
        son = f"kalan ~{sure_yaz(kalan)}"
    out = [v["baslik"], f"{'█' * dolu}{'░' * (genislik - dolu)}  %{int(toplam * 100)}  {son}", ""]
    for i, a in enumerate(v["adimlar"]):
        ad = ADLAR.get(a["ad"], a["ad"])
        if v["durum"] == "bitti" or i < v["adim"]:
            out.append(f"  ✓ {ad}")
        elif i == v["adim"]:
            im = "✗" if olu or v["durum"] == "hata" else "▶"
            out.append(f"  {im} {ad}  %{int(oran * 100)}" + (f"  ({v['not']})" if v["not"] else ""))
        else:
            out.append(f"  · {ad}")
    return out


def _son_is(seanslar: Path, basladi: float) -> Path | None:
    """En son yazılan iş; izleyici açılmadan 1 dk önce bitmiş olanlar eski sayılır."""
    yollar = [(p.stat().st_mtime, p) for p in Path(seanslar).glob(f"*/{Y.ARAC}/ilerleme.json")]
    yollar = [x for x in yollar if x[0] > basladi - 60]
    return max(yollar)[1] if yollar else None


def izle(seans: Path | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if os.name == "nt":
        os.system("")  # eski konsolda ANSI kodlarını açar
    if seans is None:
        from tools.kanal import kanal
        seanslar = kanal().seanslar
    basladi = time.time()
    print("İş bekleniyor...", flush=True)
    onceki = 1
    while True:
        yol = Y.arac(seans) / "ilerleme.json" if seans else _son_is(seanslar, basladi)
        try:
            v = json.loads(yol.read_text(encoding="utf-8")) if yol else None
        except (OSError, ValueError):
            v = None
        if v:
            en = os.get_terminal_size().columns - 1 if sys.stdout.isatty() else 200
            satirlar = [s[:en] for s in ciz(v, time.time())]  # taşan satır imleç hesabını bozar
            print(f"\x1b[{onceki}F\x1b[J" + "\n".join(satirlar), flush=True)
            onceki = len(satirlar)
            if v["durum"] != "calisiyor":
                return
        time.sleep(1)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit("Kullanım: python -m tools.ilerleme [<seans>]")
    try:
        izle(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
    except KeyboardInterrupt:
        pass
