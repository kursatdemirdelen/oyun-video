"""Aday anları bulma (aksiyon, temas, konuşma, sinematik) ve önizleme üretimi.

Kullanım: python -m tools.adaylar <seans>
Çıktı: onizleme/adaylar.json, onizleme/NN_<tur>.jpg/.mp4, onizleme/adaylar.md
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.ortak import FF, Aday, Kelime, json_oku, json_yaz, videolar

TURLER = ("aksiyon", "temas", "konusma", "sinematik")
VARSAYILAN_ADLAR = {"aksiyon": "aksiyon", "temas": "temas", "konusma": "konuşma", "sinematik": "sinematik"}


def tur_adi(tur: str, seans: Path | None = None) -> str:
    """Aday türünün görünen adı: oyun profilindeki `aday_adlari`, yoksa genel ad (iç kimlik değişmez).
    Eski seanslardaki `drift` türü ve profildeki `drift` anahtarı `aksiyon` sayılır."""
    from tools.kanal import oyun, seans_oyunu
    o = seans_oyunu(seans) if seans else oyun()
    tur = "aksiyon" if tur == "drift" else tur
    ad = o.aday_adlari.get(tur) or (o.aday_adlari.get("drift") if tur == "aksiyon" else None)
    return ad or VARSAYILAN_ADLAR.get(tur, tur)


def _z(a) -> np.ndarray:
    a = np.asarray(a, dtype=np.float32)
    return (a - a.mean()) / (a.std() + 1e-6)


def _kimlik(tur: str, video: str, bas: float) -> str:
    return f"{tur[0].upper()}{bas:07.1f}_{Path(video).stem}"


def _cakismasiz(puan: np.ndarray, w: int, k: int) -> list[int]:
    """Kayan pencere puanından birbirine çakışmayan en iyi k başlangıç indeksi."""
    secilen, dolu = [], np.zeros(len(puan) + w, bool)
    for i in np.argsort(puan)[::-1]:
        if dolu[i:i + w].any():
            continue
        secilen.append(int(i))
        dolu[max(0, i - w // 2):i + w + w // 2] = True
        if len(secilen) == k:
            break
    return secilen


def drift_adaylari(oz: dict, sure_sn: float = 8, k: int = 8) -> list[Aday]:
    n = min(len(oz["loud"]), len(oz["hi"]), len(oz["motion"]))
    s = 0.5 * _z(oz["hi"][:n]) + 0.3 * _z(oz["loud"][:n]) + 0.2 * _z(oz["motion"][:n])
    w = int(sure_sn / oz["adim"])
    if n < w:
        return []
    roll = np.convolve(s, np.ones(w) / w, mode="valid")
    return [Aday(_kimlik("aksiyon", oz["video"], i * oz["adim"]), oz["video"], i * oz["adim"], sure_sn,
                 "aksiyon", round(float(roll[i]), 3)) for i in _cakismasiz(roll, w, k)]


def temas_adaylari(oz: dict, esik_db: float = 6, k: int = 6) -> list[Aday]:
    loud = np.asarray(oz["loud"])
    j = np.diff(loud, prepend=loud[0])
    out: list[Aday] = []
    for i in np.argsort(j)[::-1]:
        if j[i] < esik_db or len(out) == k:
            break
        t = i * oz["adim"]
        if any(abs(t - (a.bas + 2)) < 6 for a in out):
            continue
        bas = max(0.0, t - 2)
        out.append(Aday(_kimlik("temas", oz["video"], bas), oz["video"], bas, 4, "temas", round(float(j[i]), 2)))
    return out


def konusma_adaylari(kelimeler: list[Kelime], oz: dict, pencere: float = 8, k: int = 8) -> list[Aday]:
    if not kelimeler:
        return []
    sure = max(len(oz["loud"]) * oz["adim"], max(x.son for x in kelimeler))
    izgara = 0.1
    m = int(np.ceil(sure / izgara)) + 1
    aktif = np.zeros((2, m), bool)
    for x in kelimeler:
        aktif[min(x.iz, 1), int(x.bas / izgara):int(x.son / izgara) + 1] = True
    ortak = aktif[0] & aktif[1]
    mik = _z(oz["mik_loud"]) if oz.get("mik_loud") else None
    baslar = np.arange(0, max(sure - pencere, 0) + 1e-9, 1.0)
    puan = np.zeros(len(baslar))
    for n, b in enumerate(baslar):
        sayi = sum(1 for x in kelimeler if b <= x.bas < b + pencere)
        if sayi < 3:
            puan[n] = -1e9
            continue
        cakisma = ortak[int(b / izgara):int((b + pencere) / izgara)].sum() * izgara
        ek = float(mik[int(b / oz["adim"]):int((b + pencere) / oz["adim"])].mean()) if mik is not None else 0.0
        puan[n] = sayi + 2 * cakisma + ek
    out = []
    for i in _cakismasiz(puan, int(pencere), k):
        if puan[i] <= -1e9:
            continue
        b = float(baslar[i])
        metin = " ".join(x.metin for x in sorted(kelimeler, key=lambda x: x.bas) if b <= x.bas < b + pencere)
        out.append(Aday(_kimlik("konusma", oz["video"], b), oz["video"], b, pencere, "konusma",
                        round(float(puan[i]), 2), metin))
    return out


def sinematik_adaylari(oz: dict, arac: list[float], pencere: float = 6, k: int = 4) -> list[Aday]:
    """Araç net görünüyor, lastik sesi ve hareket görece düşük: tekrar/drone kamerası adayı."""
    if not arac:
        return []
    adim = oz["adim"]
    g = np.repeat(np.asarray(arac, dtype=np.float32), int(round(1 / adim)))
    n = min(len(g), len(oz["hi"]), len(oz["motion"]))
    s = _z(g[:n]) - 0.5 * _z(oz["hi"][:n]) - 0.5 * _z(oz["motion"][:n])
    w = int(pencere / adim)
    if n < w:
        return []
    roll = np.convolve(s, np.ones(w) / w, mode="valid")
    gort = np.convolve(g[:n], np.ones(w) / w, mode="valid")
    return [Aday(_kimlik("sinematik", oz["video"], i * adim), oz["video"], i * adim, pencere, "sinematik",
                 round(float(roll[i]), 3)) for i in _cakismasiz(roll, w, k) if gort[i] >= 0.5]


def menu_filtresi(adaylar: list[Aday], arac: list[float], esik: float = 0.3) -> list[Aday]:
    """Araç görünmeyen pencereler (menü, mağaza, harita) elenir. arac: saniyede bir güven."""
    if not arac:
        return adaylar
    out = []
    for a in adaylar:
        parca = arac[int(a.bas):max(int(a.bas) + 1, int(np.ceil(a.bas + a.sure)))]
        if parca and float(np.mean(parca)) >= esik:
            out.append(a)
    return out


def adaylari_bul(seans: Path, sadece: set[str] | None = None) -> list[Aday]:
    """Kayıtların aday listesi; `sadece` verilirse yalnız bu adlı kayıtlar (konuşma bölümlerinin yedeği)."""
    seans = Path(seans)
    tum: list[Aday] = []
    for v in videolar(Y.kayitlar(seans)):
        if sadece is not None and v.name not in sadece:
            continue
        a = Y.arac(seans)
        oz = json_oku(a / f"{v.stem}.ozellik.json")
        arac_yol = a / f"{v.stem}.arac.json"
        arac = json_oku(arac_yol)["guven"] if arac_yol.exists() else []
        kel = []
        for iz in (0, 1):
            p = a / f"{v.stem}.iz{iz}.kelimeler.json"
            if p.exists():
                kel += [Kelime(**d) for d in json_oku(p)]
        adaylar = (drift_adaylari(oz) + temas_adaylari(oz) + konusma_adaylari(kel, oz)
                   + sinematik_adaylari(oz, arac))
        tum += menu_filtresi(adaylar, arac)
    tum.sort(key=lambda x: (TURLER.index(x.tur), -x.puan))
    json_yaz(Y.secim(seans) / "adaylar.json", tum)
    return tum


def onizleme_kare_ve_klip(kaynak: Path, bas: float, sure: float, hedef: Path, ad: str, ust_kirp: int,
                          genislik: int = 640, crf: int = 28, iki_iz: bool = False) -> None:
    """`hedef/<ad>.jpg` (5 karelik şerit) ve `hedef/<ad>.mp4` (küçük önizleme klibi). iki_iz: iz 0 ve 1 karışık."""
    kirp = f"crop=iw:ih-{2 * ust_kirp}:0:{ust_kirp}"
    giris = [FF, "-v", "error", "-y", "-ss", str(bas), "-t", str(sure), "-i", str(kaynak)]
    subprocess.run([*giris, "-vf", f"{kirp},fps={5 / sure},scale=384:-2,tile=5x1:padding=2",
                    "-frames:v", "1", str(hedef / f"{ad}.jpg")], check=True)
    ses = (["-filter_complex", "[0:a:0][0:a:1]amix=inputs=2:duration=first:normalize=0[a]", "-map", "[a]"]
           if iki_iz else ["-map", "0:a:0"])
    subprocess.run([*giris, "-map", "0:v", *ses, "-vf", f"{kirp},scale={genislik}:-2",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
                    "-c:a", "aac", "-b:a", "96k", str(hedef / f"{ad}.mp4")], check=True)


def onizleme_uret(seans: Path, adaylar: list[Aday]) -> Path:
    seans = Path(seans)
    hedef = Y.secim(seans)
    hedef.mkdir(parents=True, exist_ok=True)
    from tools.kanal import seans_oyunu
    k = seans_oyunu(seans).ust_kirp
    satirlar = ["| No | Tür | Kaynak | Saniye | Süre | Metin |", "|---|---|---|---|---|---|"]
    for no, a in enumerate(adaylar, 1):
        onizleme_kare_ve_klip(Y.kayitlar(seans) / a.video, a.bas, a.sure, hedef, f"{no:02d}_{a.tur}", k)
        metin = a.metin.replace("|", "/")
        satirlar.append(f"| {no} | {tur_adi(a.tur, seans)} | {a.video} | {a.bas:.1f} | {a.sure:g} | {metin} |")
    md = hedef / "adaylar.md"
    md.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    return md


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Kullanım: python -m tools.adaylar <seans>")
    s = Path(sys.argv[1])
    bulunan = adaylari_bul(s)
    print(onizleme_uret(s, bulunan), len(bulunan), "aday")
