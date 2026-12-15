"""Kurgu planından DaVinci Resolve'un içe aktardığı FCPXML 1.9 zaman çizelgesi yazar.

İz düzeni: V1 kayıt parçaları (yalnız görüntü), V2/V3 şeffaf tam kare PNG'ler, A1 parça başı ses WAV'ı,
A2 müzik. Resolve `srcEnable`'ı yok saydığı için kayıt asset'i `hasAudio="0"` tanımlanır; küçük PNG'leri
kareyi dolduracak kadar büyüttüğü için görseller kayıt çözünürlüğünde tam kare verilmelidir.
"""
from __future__ import annotations

import argparse
import tempfile
import wave
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import numpy as np
from PIL import Image

from tools import kurgu
from tools import yollar as Y
from tools.efekt_gorsel import resolve_gorselleri
from tools.efekt_ses import efekt_wav_uret, fon_araliklari
from tools.kanal import kanal, seans_oyunu
from tools.kelimeler import kelimeleri_oku
from tools.klip import ARA_SES, GENIS, ff_calistir, video_kodla
from tools.marka_video import bitis_uret, giris_uret
from tools.muzik import muzik_araliklari, muzik_wav_uret
from tools.ortak import Kelime, incele, json_oku
from tools.parca import donma_uret, mim_uret, parca_uret, ses_parca_uret
from tools.plan import derleme_parcalari, plan_dogrula
from tools.sansur import sansurlenecek, sozluk_oku, yildizla
from tools.transkript import srt_yaz

FPS = 60


def _kare(sn: float, fps: int = FPS) -> int:
    return round(float(sn) * fps)


def _z(kare: int, fps: int = FPS) -> str:
    return "0s" if kare == 0 else f"{kare}/{fps}s"


def zaman(sn: float, fps: int = FPS) -> str:
    """Saniyeyi kare sınırına yuvarlanmış FCPXML rasyonel zamanına çevirir ("N/60s")."""
    return _z(_kare(sn, fps), fps)


def dosya_url(yol: Path) -> str:
    return "file:///" + quote(Path(yol).resolve().as_posix(), safe="/:")


def fcpxml_yaz(hedef: Path, parcalar: list[dict], videolar: dict, gorseller: list[dict],
               muzik: dict | None, ad: str, boyut: tuple[int, int] = (2560, 1440), fps: int = FPS,
               kirp: float | None = None, efekt_ses: dict | None = None) -> Path:
    """parcalar: {"video", "bas", "sure", "ses"?, "ses_bas"?, "ses_sure"?} (zaman çizelgesi sırasında);
    videolar: {kayıt yolu: süre sn}; gorseller: {"dosya", "zaman" (çizelgede sn), "sure", "iz": 2..4};
    muzik: {"dosya", "sure"} ya da None. `kirp` (px): kayıt klipleri üst/alttan o kadar kırpılıp dikeyde
    gerilir (önizlemedeki `crop=iw:ih-2k`, `scale=W:H` ile aynı görünüm); görseller etkilenmez."""
    if not parcalar:
        raise ValueError("Zaman çizelgesinde parça yok")
    W, H = boyut
    kok = ET.Element("fcpxml", version="1.9")
    kaynaklar = ET.SubElement(kok, "resources")
    ET.SubElement(kaynaklar, "format", id="r1", name=f"FFVideoFormat{W}x{H}p{fps}",
                  frameDuration=f"1/{fps}s", width=str(W), height=str(H), colorSpace="1-1-1 (Rec. 709)")
    sayac = iter(range(2, 10**6))
    onbellek: dict[tuple, str] = {}

    def asset(anahtar: tuple, kur) -> str:
        if anahtar not in onbellek:
            onbellek[anahtar] = f"r{next(sayac)}"
            kur(onbellek[anahtar])
        return onbellek[anahtar]

    def media(el: ET.Element, yol: Path) -> None:
        ET.SubElement(el, "media-rep", kind="original-media", src=dosya_url(yol))

    def video_asset(yol: Path) -> str:
        def kur(rid):
            el = ET.SubElement(kaynaklar, "asset", id=rid, name=Path(yol).stem, start="0s",
                               duration=_z(_kare(videolar[yol], fps), fps), hasVideo="1", hasAudio="0",
                               format="r1", videoSources="1")
            media(el, yol)
        return asset(("v", yol), kur)

    def ses_asset(yol: Path, sure: float) -> str:
        def kur(rid):
            el = ET.SubElement(kaynaklar, "asset", id=rid, name=Path(yol).stem, start="0s",
                               duration=_z(_kare(sure, fps), fps), hasAudio="1", audioSources="1",
                               audioChannels="2", audioRate="48000")
            media(el, yol)
        return asset(("a", yol), kur)

    def gorsel_asset(yol: Path) -> str:
        def kur(rid):
            gw, gh = Image.open(yol).size
            fid = f"{rid}f"
            ET.SubElement(kaynaklar, "format", id=fid, name="FFVideoFormatRateUndefined",
                          width=str(gw), height=str(gh))
            el = ET.SubElement(kaynaklar, "asset", id=rid, name=Path(yol).stem, start="0s", duration="0s",
                               hasVideo="1", format=fid, videoSources="1")
            media(el, yol)
        return asset(("g", yol), kur)

    # Parçalar kare cinsinden yerleşir: offset'ler yuvarlanmış sürelerin toplamı, kayma birikmez.
    yerlesim, off = [], 0
    for p in parcalar:
        sure = _kare(p["sure"], fps)
        if sure <= 0:
            raise ValueError(f"Parça süresi bir kareden kısa: {p}")
        yerlesim.append((p, off, _kare(p["bas"], fps), sure))
        off += sure
    toplam = off

    proje = ET.SubElement(ET.SubElement(ET.SubElement(kok, "library"), "event", name=ad), "project", name=ad)
    seq = ET.SubElement(proje, "sequence", format="r1", duration=_z(toplam, fps), tcStart="0s", tcFormat="NDF",
                        audioLayout="stereo", audioRate="48k")
    spine = ET.SubElement(seq, "spine")
    klipler = []
    for i, (p, off, bas, sure) in enumerate(yerlesim):
        k = ET.SubElement(spine, "asset-clip", ref=video_asset(p["video"]), offset=_z(off, fps),
                          start=_z(bas, fps), duration=_z(sure, fps), name=f"{i + 1:02d} {Path(p['video']).stem}",
                          tcFormat="NDF")
        if kirp and not p.get("marka"):
            ET.SubElement(k, "adjust-transform", scale=f"1 {H / (H - 2 * kirp):.6f}")
        if p.get("ses"):
            ET.SubElement(k, "asset-clip", ref=ses_asset(p["ses"], p["ses_sure"]), lane="-1", offset=_z(bas, fps),
                          start=_z(_kare(p.get("ses_bas", 0.0), fps), fps), duration=_z(sure, fps),
                          name=f"ses {i + 1:02d}")
        klipler.append(k)

    for g in sorted(gorseller, key=lambda g: g["zaman"]):
        an = _kare(g["zaman"], fps)
        if not 0 <= an < toplam:
            raise ValueError(f"Görsel zaman çizelgesi dışında: {g['dosya']} @ {g['zaman']} sn")
        i = max(j for j, (_, off, _, _) in enumerate(yerlesim) if off <= an)
        _, off, bas, _ = yerlesim[i]
        ET.SubElement(klipler[i], "video", ref=gorsel_asset(g["dosya"]), lane=str(int(g["iz"]) - 1),
                      offset=_z(bas + an - off, fps), duration=_z(_kare(g["sure"], fps), fps),
                      name=Path(g["dosya"]).stem)

    if muzik:
        _, _, bas, _ = yerlesim[0]
        ET.SubElement(klipler[0], "asset-clip", ref=ses_asset(muzik["dosya"], muzik["sure"]), lane="-2",
                      offset=_z(bas, fps), start="0s", duration=_z(min(_kare(muzik["sure"], fps), toplam), fps),
                      name="muzik")

    if efekt_ses:  # ses efektleri tek iz: {"dosya", "sure"}
        _, _, bas, _ = yerlesim[0]
        ET.SubElement(klipler[0], "asset-clip", ref=ses_asset(efekt_ses["dosya"], efekt_ses["sure"]), lane="-3",
                      offset=_z(bas, fps), start="0s",
                      duration=_z(min(_kare(efekt_ses["sure"], fps), toplam), fps), name="efektler")

    ET.indent(kok, space=" ")
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    govde = ET.tostring(kok, encoding="unicode")
    hedef.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n' + govde + "\n", encoding="utf-8")
    return hedef


def _cizelge_baslari(parcalar: list[dict], fps: int = FPS) -> list[float]:
    """Parçaların zaman çizelgesindeki başlangıçları (fcpxml_yaz ile aynı kare yuvarlaması)."""
    off, baslar = 0, []
    for p in parcalar:
        baslar.append(off / fps)
        off += _kare(p["sure"], fps)
    return baslar


def altyazi_srt(parcalar: list[dict], seans: Path, sozluk: list[str] | None, hedef: Path) -> Path:
    """Parçalardaki (düzeltmeli) kelimeleri zaman çizelgesine taşıyıp SRT yazar; sözlükteki kelimeler yıldızlanır.
    Parçanın `altyazi` ayarı önizlemeyle aynı: True iki iz, 0/1 yalnız o iz, False/None yok."""
    seans = Path(seans)
    tum: list[Kelime] = []
    for p, t0 in zip(parcalar, _cizelge_baslari(parcalar)):
        alt = p.get("altyazi", True)
        if alt is False or alt is None:
            continue
        bas, sure = float(p["bas"]), float(p["sure"])
        for iz in ((0, 1) if alt is True else (int(alt),)):
            kel = [k for k in kelimeleri_oku(seans, Path(p["video"]).stem, iz) if k.son > bas and k.bas < bas + sure]
            maske = {id(k) for k in sansurlenecek(kel, sozluk)} if sozluk else set()
            tum += [Kelime(yildizla(k.metin) if id(k) in maske else k.metin, round(t0 + max(k.bas - bas, 0), 3),
                           round(t0 + min(k.son - bas, sure), 3), k.iz) for k in kel]
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    srt_yaz(sorted(tum, key=lambda k: k.bas), hedef)
    return hedef


def _ort_db(sesler: list[tuple[Path, float, float]]) -> float:
    """WAV'ların (yol, başlangıç sn, süre sn) aralıklarının birlikte ortalama seviyesi (dB, volumedetect gibi)."""
    toplam, n = 0.0, 0
    for yol, bas, sure in sesler:
        with wave.open(str(yol)) as w:
            w.setpos(round(bas * w.getframerate()))
            x = np.frombuffer(w.readframes(round(sure * w.getframerate())), np.int16).astype(np.float64) / 32768
        toplam, n = toplam + float(np.sum(x * x)), n + x.size
    return 10 * np.log10(max(toplam / max(n, 1), 1e-12))


OKU = """# {baslik}: DaVinci Resolve paketi

## İçe aktarma

1. Resolve'da yeni bir proje aç.
2. **File › Import › Timeline…** → `zaman_cizelgesi.fcpxml`. Load XML penceresinde varsayılanlar yeterli
   (proje ayarları otomatik kurulur: 2560x1440, 60 fps; kaynaklar Media Pool'a alınır).
3. Altyazı: Media Pool'a **Ctrl+I** ile `altyazi.srt`'yi al, zaman çizelgesinin en başına (00:00:00:00)
   sürükle; Resolve kendi altyazı izini (ST1) açar. Küfürler altyazıda yıldızlı, seste bip'li.

## İz düzeni

| İz | İçerik |
|----|--------|
| V1 | Kayıt parçaları, araya giren hazır klipler (yalnız görüntü; üst/alt {kirp} px kırpılmış: Inspector › Transform › Zoom Y) |
| V3 | Efekt görselleri/tekrar yazıları (sabit kare; pop/kay/sars girişi burada yok) |
| V4 | Müzik künyesi |
| A1 | Parça sesi: oyun + Discord + mikrofon, bip'li. Her WAV'da parçanın iki yanında 2 sn pay var: kesimi uzatabilirsin. |
| A2 | Müzik (döngülü, konuşmalarda kısık, başı/sonu fade'li; kısa müzik efekti çalarken susar) |
| A3 | Ses efektleri (`efektler.wav`, tek iz; kurgudaki konuşma kısması burada yok) |

## Notlar

- Kayıt kopyalanmadı; orijinal dosyadan okunur. Kayıt taşınırsa Media Pool'da **Relink**.
- Önizlemedeki açılış (0.5 sn) ve kapanış (0.8 sn) kararması burada yok; istersen başa/sona **Dip to Color** ekle.
- Araya giren mim, donma ve ağır çekim hazır kliptir (`klip/`); sesi A1'de.
- Yakınlaşma (zoom) efektleri pakete girmez: önizlemede görülen yerlere Inspector › Zoom ile anahtar kare ekle.
- Paketi yeniden üretmek mevcut klasörü silmez, `.arac/yedek/resolve_eski_<zaman>` olarak kenara alır.

## Render

**Deliver**: H.264 ya da H.265, 2560x1440, 60 fps; ses AAC 320 kbps.
"""


def paket_uret(seans: Path, sansursuz: bool = False, kirp: float | None = None) -> Path:
    """`kurgu.json` derlemesinden `<seans>/resolve/` paketini üretir: zaman_cizelgesi.fcpxml, ses/pNNN.wav,
    muzik.wav, gorsel/*.png, altyazi.srt, OKU.md. Zamanlama önizlemeyle birebir (aynı parça listesi ve katmanlar).
    Var olan paket `.arac/yedek/resolve_eski_<zaman>/` olarak kenara alınır."""
    seans = Path(seans).resolve()
    if kirp is None:
        kirp = seans_oyunu(seans).ust_kirp
    plan = json_oku(seans / "kurgu.json")
    plan_dogrula(plan, seans)
    parcalar = plan.get("derleme") or []
    if not parcalar:
        raise ValueError("Derlemede parça yok")
    parcalar = derleme_parcalari(plan, seans)  # derlemeyle aynı (kırpılmış, donmada bölünmüş) liste
    muzik = plan.get("muzik")
    sozluk = None if sansursuz else sozluk_oku()

    hedef = Y.resolve(seans)
    if hedef.exists():
        eski = Y.arac(seans) / "yedek" / f"resolve_eski_{datetime.now():%Y%m%d_%H%M%S}"
        eski.parent.mkdir(parents=True, exist_ok=True)
        hedef.rename(eski)
    cizelge = []
    vkod = video_kodla(False)

    def hazir(klip: Path) -> dict:
        """Üretilmiş klibin çizelge öğesi: kayıttan değil kendi dosyasından okunur, sesi ayrı WAV."""
        ses = hedef / "ses" / f"{klip.stem}.wav"
        ff_calistir(["-i", klip, "-map", "0:a", *ARA_SES, ses])
        sure = _kare(incele(klip).sure) / FPS
        return {"video": klip, "bas": 0.0, "sure": sure, "altyazi": False, "marka": True, "ses": ses, "ses_bas": 0.0,
                "ses_sure": sure}

    (hedef / "ses").mkdir(parents=True, exist_ok=True)
    (hedef / "klip").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="carx_resolve_") as g:
        gecici = Path(g)

        def kayittan(p: dict, yol: Path, **degisen) -> Path:  # efektler ayrı izlerde: klibe yakılmaz
            return parca_uret({**p, "efekt": [], **degisen}, seans, yol, False, sozluk, None, None, gecici, vkod=vkod)

        for i, p in enumerate(parcalar):
            if p.get("yavas"):
                cizelge.append(hazir(kayittan(p, hedef / "klip" / f"p{i:03d}_yavas.mov")))
            else:
                ses = ses_parca_uret(p, seans, hedef / "ses" / f"p{i:03d}.wav", sozluk)
                cizelge.append({**p, **ses, "video": Y.kayitlar(seans) / p["video"]})
            if p.get("donma"):
                kuyruk = min(float(p["sure"]), 0.3)  # donan kare parçanın son karesi
                son = kayittan(p, gecici / f"d{i:03d}.mov", bas=float(p["bas"]) + float(p["sure"]) - kuyruk,
                               sure=kuyruk, altyazi=False)
                cizelge.append(hazir(donma_uret(son, p["donma"]["kelime"], float(p["donma"]["sure"]),
                                                hedef / "klip" / f"p{i:03d}_donma.mov", False, GENIS, gecici, vkod=vkod)))
            if p.get("mim"):
                cizelge.append(hazir(mim_uret(kanal().mimler / p["mim"], hedef / "klip" / f"p{i:03d}_mim.mov", False,
                                              GENIS, p.get("mim_kesit"), vkod=vkod)))
    ref = _ort_db([(p["ses"], p["ses_bas"], p["sure"]) for p in cizelge if not p.get("marka")]) if muzik else None
    gsn = 0.0  # kanal girişi/bitişi: derlemeyle aynı klipler, kayıt kırpması uygulanmaz
    if plan.get("giris", kurgu.MARKA_VARSAYILAN):
        g = giris_uret(hedef / "marka" / "giris.mov", GENIS, vkod)
        gsn = _kare(incele(g).sure) / FPS
        cizelge.insert(0, {"video": g, "bas": 0.0, "sure": gsn, "altyazi": False, "marka": True})
    if plan.get("bitis", kurgu.MARKA_VARSAYILAN):
        b = bitis_uret(hedef / "marka" / "bitis.mov", GENIS, vkod)
        cizelge.append({"video": b, "bas": 0.0, "sure": _kare(incele(b).sure) / FPS, "altyazi": False, "marka": True})
    katmanlar = [{**k, "zaman": k["zaman"] + gsn}
                 for k in kurgu.kunye_katmani(plan, GENIS, hedef / "gorsel")]
    katmanlar += resolve_gorselleri(parcalar, GENIS, gsn, hedef / "gorsel" / "efekt")
    sure = sum(_kare(p["sure"]) for p in cizelge) / FPS
    ew = efekt_wav_uret(parcalar, sure, gsn, hedef / "efektler.wav")
    es = {"dosya": ew, "sure": sure} if ew else None
    mz = None
    if muzik:
        aralik, kisma = muzik_araliklari(muzik, seans, parcalar)
        konusma = [(a + gsn, b + gsn) for a, b in aralik]
        fon = [(a + gsn, b + gsn, o) for a, b, o in fon_araliklari(parcalar)]
        mz = {"dosya": muzik_wav_uret(muzik, konusma, sure, ref, hedef / "muzik.wav", kisma, fon), "sure": sure}
    videolar = {p["video"]: incele(p["video"]).sure for p in cizelge}
    fcpxml_yaz(hedef / "zaman_cizelgesi.fcpxml", cizelge, videolar, katmanlar, mz, ad=plan["baslik"], kirp=kirp,
               efekt_ses=es)
    altyazi_srt(cizelge, seans, sozluk, hedef / "altyazi.srt")
    (hedef / "OKU.md").write_text(OKU.format(baslik=plan["baslik"], kirp=kirp or 0), encoding="utf-8")
    return hedef


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Kurgu planından DaVinci Resolve paketi üretir.")
    ap.add_argument("seans", type=Path)
    ap.add_argument("--sansursuz", action="store_true")
    a = ap.parse_args()
    print(paket_uret(a.seans, a.sansursuz))
