"""Araç tespiti (menü filtresi) ve Shorts için takipli dikey kesim yolu.

Kullanım: python -m tools.tespit <seans>   → analiz/<stem>.arac.json (saniyede bir araç güveni)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.ilerleme import sirala
from tools.kanal import TAKIP_SINIFLARI, seans_oyunu
from tools.ortak import FF, incele, json_yaz, videolar

KOK = Path(__file__).resolve().parents[1]
TAKIP_GENISLIK = 960
TAKIP_FPS = 30
# Dikey kesimin kaynak genişliğine oranı: (1440 - 2*44) * 9/16 / 2560


def kesim_orani(ust_kirp: int, yukseklik: int = 1440, genislik: int = 2560) -> float:
    """Dikey (9:16) kesimin en dar genişliği, kaynak genişliğine oran (kaynakta `ust_kirp` px üst/alt kırpılmış)."""
    return (yukseklik - 2 * ust_kirp) * 9 / 16 / genislik


KESIM_ORAN = kesim_orani(0)
ZOOM_MARJ = 1.3  # kesim genişliği = araç genişliği × marj (araç kesimin ~%77'sini kaplar)
IKINCI_MIN_ORAN = 0.3  # ikinci araç, oyuncu aracının genişliğinin en az bu kadarı olmalı (uzaktakini sayma)
IKILI_MAX = 0.6        # iki aracın birleşik genişliği (kaynak oranı) bunu aşarsa yalnız oyuncu
HEDEF = (0.5, 0.65)  # kovalama kamerasında oyuncu aracının tipik yeri (normalize)


def model_yukle():
    from ultralytics import YOLO
    return YOLO(str(KOK / "models" / "yolo26n.pt"))


def _kareler(video: Path, vf: str, ss: float | None = None, t: float | None = None, ust_kirp: int = 0):
    """ffmpeg ile bgr24 kareler üretir: (genislik, yukseklik, kare dizisi üreteci)."""
    b = incele(video)
    gen = TAKIP_GENISLIK
    yuk = int(round((b.yukseklik - 2 * ust_kirp) * gen / b.genislik / 2)) * 2
    zaman = (["-ss", str(ss)] if ss is not None else []) + (["-t", str(t)] if t is not None else [])
    cmd = [FF, "-v", "error", *zaman, "-i", str(video), "-an",
           "-vf", f"crop=iw:ih-{2 * ust_kirp}:0:{ust_kirp},{vf},scale={gen}:{yuk}",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    boy = gen * yuk * 3

    def ureteç():
        try:
            while True:
                buf = p.stdout.read(boy)
                if len(buf) < boy:
                    break
                yield np.frombuffer(buf, np.uint8).reshape(yuk, gen, 3)
        finally:
            p.stdout.close()
            p.wait()
    return gen, yuk, ureteç()


def arac_varligi(video: Path, model, adim: float = 1.0, siniflar: list[int] | None = None,
                 ust_kirp: int = 0) -> list[float]:
    """Saniyede bir, takip edilen sınıftan (varsayılan araç) en güvenli tespitin güveni."""
    siniflar = siniflar or TAKIP_SINIFLARI["arac"]
    _, _, kareler = _kareler(video, f"fps={1 / adim}", ust_kirp=ust_kirp)
    sonuc = []
    for kare in kareler:
        r = model.predict(kare, classes=siniflar, verbose=False)[0]
        sonuc.append(round(float(r.boxes.conf.max()) if len(r.boxes) else 0.0, 3))
    return sonuc


def oyuncu_izi_sec(izler: dict[int, list[tuple]], W: int, H: int) -> int:
    """Görünme oranı × hedef noktaya yakınlık × normalize alan en yüksek iz."""
    en_uzun = max(len(v) for v in izler.values())
    alanlar = {i: np.mean([w * h for _, _, _, w, h in v]) for i, v in izler.items()}
    en_buyuk = max(alanlar.values()) or 1.0
    puanlar = {}
    for i, v in izler.items():
        cx = np.mean([p[1] for p in v]) / W
        cy = np.mean([p[2] for p in v]) / H
        yakinlik = max(0.0, 1 - np.hypot(cx - HEDEF[0], cy - HEDEF[1]) / 0.8)
        puanlar[i] = (len(v) / en_uzun) * yakinlik * (alanlar[i] / en_buyuk)
    return max(puanlar, key=puanlar.get)


def merkez_yolu(noktalar: list[tuple[float, float]], sure: float, fps: int = 60,
                pencere_sn: float = 0.5, max_hiz: float = 0.35) -> list[float]:
    """Kare başına yatay merkez (0–1): doğrusal doldurma, hareketli ortalama, hız sınırı."""
    n = int(round(sure * fps))
    if not noktalar:
        return [0.5] * n
    t = np.arange(n) / fps
    ts, xs = zip(*sorted(noktalar))
    y = np.interp(t, ts, xs)
    k = max(1, int(pencere_sn * fps))
    if k > 1:
        y = np.convolve(np.pad(y, (k // 2, k - 1 - k // 2), mode="edge"), np.ones(k) / k, mode="valid")
    adim = max_hiz / fps
    cikti = np.empty_like(y)
    cikti[0] = y[0]
    for i in range(1, n):
        cikti[i] = cikti[i - 1] + np.clip(y[i] - cikti[i - 1], -adim, adim)
    return np.clip(cikti, 0, 1).tolist()


def _birlestir(araliklar: list[tuple[float, float]], tolerans: float = 0.2) -> list[tuple[float, float]]:
    sonuc: list[list[float]] = []
    for a, b in sorted(araliklar):
        if sonuc and a - sonuc[-1][1] <= tolerans:
            sonuc[-1][1] = max(sonuc[-1][1], b)
        else:
            sonuc.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in sonuc]


def dolgu_araliklari(izler_oyuncu: list[tuple], sure: float, kesim_oran: float = KESIM_ORAN,
                     kayip_sn: float = 1.0) -> list[tuple[float, float]]:
    """Kutu dikey kesime sığmıyorsa ya da iz kayipsn'den uzun kayıpsa tam kare dolgu aralıkları.
    izler_oyuncu: [(t, cx, cy, w, h)] normalize (0–1)."""
    if not izler_oyuncu:
        return [(0.0, round(sure, 3))]
    araliklar = []
    zamanlar = [0.0] + [p[0] for p in izler_oyuncu] + [sure]
    for a, b in zip(zamanlar, zamanlar[1:]):
        if b - a > kayip_sn:
            araliklar.append((a, b))
    genis = [p[0] for p in izler_oyuncu if p[3] > kesim_oran]
    if genis:
        bas = genis[0]
        for onceki, simdiki in zip(genis, genis[1:]):
            if simdiki - onceki > 0.2:
                araliklar.append((bas, onceki))
                bas = simdiki
        araliklar.append((bas, genis[-1]))
    return _birlestir(araliklar)


def kadraj_yolu(izler_oyuncu: list[tuple], sure: float, fps: int = 60,
                kayip_sn: float = 1.0, kesim_oran: float = KESIM_ORAN) -> list[float]:
    """Kare başına kesim genişliği (kaynak genişliğine oran): en az `kesim_oran`, en çok 1.0 (tam kare).
    Araç genişledikçe ve iz kayboldukça yumuşakça uzaklaşır. izler_oyuncu: [(t, cx, cy, w, h)] normalize."""
    n = int(round(sure * fps))
    if not izler_oyuncu:
        return [1.0] * n
    tam = 1.0 / ZOOM_MARJ
    noktalar = [(p[0], min(p[3], tam)) for p in izler_oyuncu]
    zamanlar = [0.0] + [p[0] for p in izler_oyuncu] + [sure]
    for a, b in zip(zamanlar, zamanlar[1:]):
        if b - a > kayip_sn:
            noktalar += [(a + 0.25, tam), (b - 0.25, tam)]
    y = merkez_yolu(noktalar, sure, fps, pencere_sn=0.8, max_hiz=0.25)
    return [round(min(1.0, max(kesim_oran, w * ZOOM_MARJ)), 5) for w in y]


def ikili_kutu(oyuncu: list[tuple], digerleri: dict[float, list[tuple]]) -> list[tuple]:
    """Yakın ve yeterince büyük ikinci araç varsa oyuncu kutusunu iki aracın birleşimine genişletir
    (tandem). oyuncu: [(t, cx, cy, w, h)], digerleri: {t: [(cx, cy, w, h)]} normalize."""
    sonuc = []
    for t, cx, cy, w, h in oyuncu:
        sol, sag = cx - w / 2, cx + w / 2
        en = None
        for dcx, _, dw, _ in digerleri.get(t, []):
            if dw < IKINCI_MIN_ORAN * w:
                continue
            usol, usag = min(sol, dcx - dw / 2), max(sag, dcx + dw / 2)
            if usag - usol <= IKILI_MAX and (en is None or usag - usol < en[1] - en[0]):
                en = (usol, usag)
        sonuc.append((t, (en[0] + en[1]) / 2, cy, en[1] - en[0], h) if en else (t, cx, cy, w, h))
    return sonuc


def takip_et(video: Path, bas: float, sure: float, model, siniflar: list[int] | None = TAKIP_SINIFLARI["arac"],
             ust_kirp: int = 0) -> dict:
    """Shorts kadrajı: oyuncunun izi (`siniflar`: COCO sınıfları). `siniflar` None (hareket profili) ise tespit
    yapılmaz, sabit merkez ve en dar kesim döner."""
    kesim = kesim_orani(ust_kirp)
    if siniflar is None:
        n = int(round(sure * 60))
        return {"merkez": [0.5] * n, "dolgu": [], "genislik": [round(kesim, 5)] * n}
    b = incele(video)
    kesim = kesim_orani(ust_kirp, b.yukseklik, b.genislik)
    W, H, kareler = _kareler(video, f"fps={TAKIP_FPS}", ss=bas, t=sure, ust_kirp=ust_kirp)
    izler: dict[int, list[tuple]] = {}
    kare_kutulari: dict[float, list[tuple]] = {}
    for i, kare in enumerate(kareler):
        r = model.track(kare, persist=i > 0, classes=siniflar, tracker="bytetrack.yaml",
                        verbose=False)[0]
        if r.boxes is None or not r.boxes.is_track:
            continue
        for (cx, cy, w, h), tid in zip(r.boxes.xywh.cpu().tolist(), r.boxes.id.int().cpu().tolist()):
            izler.setdefault(tid, []).append((i / TAKIP_FPS, cx, cy, w, h))
            kare_kutulari.setdefault(i / TAKIP_FPS, []).append((tid, cx / W, cy / H, w / W, h / H))
    if not izler:
        return {"merkez": merkez_yolu([], sure), "dolgu": dolgu_araliklari([], sure, kesim),
                "genislik": kadraj_yolu([], sure, kesim_oran=kesim)}
    oyuncu_id = oyuncu_izi_sec(izler, W, H)
    norm = [(t, cx / W, cy / H, w / W, h / H) for t, cx, cy, w, h in izler[oyuncu_id]]
    digerleri = {t: [k[1:] for k in kutular if k[0] != oyuncu_id] for t, kutular in kare_kutulari.items()}
    kadraj = ikili_kutu(norm, digerleri)  # yakın ikinci araç (tandem) de kadraja girer
    return {"merkez": merkez_yolu([(p[0], p[1]) for p in kadraj], sure),
            "dolgu": dolgu_araliklari(norm, sure, kesim), "genislik": kadraj_yolu(kadraj, sure, kesim_oran=kesim)}


def tespit_et(seans: Path) -> None:
    seans = Path(seans)
    o = seans_oyunu(seans)
    siniflar = TAKIP_SINIFLARI[o.takip]
    if siniflar is None:
        print("tespit: hareket profili, nesne tespiti yok", flush=True)
        return
    model = model_yukle()
    try:
        for v in sirala(videolar(Y.kayitlar(seans)), lambda v: incele(v).sure, "kayıt"):
            json_yaz(Y.arac(seans) / f"{v.stem}.arac.json",
                     {"adim": 1.0, "guven": arac_varligi(v, model, siniflar=siniflar, ust_kirp=o.ust_kirp)})
            print("tespit:", v.name, flush=True)
    finally:
        del model
        import torch
        torch.cuda.empty_cache()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Kullanım: python -m tools.tespit <seans>")
    tespit_et(Path(sys.argv[1]))
