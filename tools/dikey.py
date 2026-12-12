"""Shorts için takipli dikey kadraj: araç genişledikçe yumuşakça uzaklaşan kesim.

Kesim araca kilitlenir; araç dar kesime sığmazsa kesim genişler ve görüntü dikey karenin ortasında
kalır, üst ve altı aynı karenin karartılmış bulanığıyla dolar. Kare kare numpy/OpenCV ile çizilir.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np

from tools.ortak import FF, incele

OW, OH = 1080, 1920
ARKA_PLAN_KARARTMA = 0.6


def kare_kadrajla(kare: np.ndarray, merkez: float, genislik: float) -> np.ndarray:
    """kare: BGR (yükseklik, genişlik, 3). merkez ve genişlik kaynak genişliğine oranla. → (1920, 1080, 3)."""
    H, W = kare.shape[:2]
    cw = min(max(int(round(genislik * W)) // 2 * 2, 2), W)
    x0 = int(round(min(max(merkez * W - cw / 2, 0), W - cw)))
    kes = kare[:, x0:x0 + cw]
    fh = int(round(OW * H / cw))
    yontem = cv2.INTER_AREA if cw > OW else cv2.INTER_LINEAR
    on = cv2.resize(kes, (OW, fh), interpolation=yontem)
    if fh >= OH:
        y0 = (fh - OH) // 2
        return np.ascontiguousarray(on[y0:y0 + OH])
    bw = int(round(H * OW / OH))  # arka plan: araç çevresinin dikey oranlı, büyütülmüş hali
    bx = int(round(min(max(x0 + cw / 2 - bw / 2, 0), W - bw)))
    kucuk = cv2.resize(kare[:, bx:bx + bw], (54, 96), interpolation=cv2.INTER_AREA)
    kucuk = cv2.GaussianBlur(kucuk, (5, 5), 0)
    arka = (cv2.resize(kucuk, (OW, OH), interpolation=cv2.INTER_LINEAR) * ARKA_PLAN_KARARTMA).astype(np.uint8)
    y0 = (OH - fh) // 2
    arka[y0:y0 + fh] = on
    return arka


def dikey_ham_uret(kaynak: Path, bas: float, sure: float, takip: dict, hedef: Path, ust_kirp: int = 0) -> Path:
    """Kaynaktan [bas, bas+sure) aralığını takip yoluna göre kadrajlayıp 1080x1920 60 fps (sessiz) yazar."""
    b = incele(kaynak)
    n = int(round(sure * 60))
    merkez, genislik = takip["merkez"], takip["genislik"]
    boy = b.genislik * (b.yukseklik - 2 * ust_kirp) * 3
    oku = subprocess.Popen(
        [FF, "-v", "error", "-ss", str(bas), "-t", str(sure), "-i", str(kaynak), "-an",
         "-vf", f"fps=60,crop=iw:ih-{2 * ust_kirp}:0:{ust_kirp}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    yaz = subprocess.Popen(
        [FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}",
         "-framerate", "60", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10",
         "-pix_fmt", "yuv420p", str(hedef)],
        stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        son = None
        for i in range(n):
            buf = oku.stdout.read(boy)
            if len(buf) < boy:
                if son is None:
                    break
                kare = son  # kaynak erken bitti: son kareyi tut
            else:
                kare = np.frombuffer(buf, np.uint8).reshape(b.yukseklik - 2 * ust_kirp, b.genislik, 3)
                son = kare
            j = min(i, len(merkez) - 1)
            yaz.stdin.write(kare_kadrajla(kare, merkez[j], genislik[j]).tobytes())
    finally:
        oku.stdout.close()
        oku.kill()
        oku.wait()
        yaz.stdin.close()
        hata = yaz.stderr.read().decode("utf-8", "replace")
        yaz.stderr.close()
        kod = yaz.wait()
    if kod:
        raise RuntimeError(f"Dikey kodlama başarısız:\n{hata[-2000:]}")
    return Path(hedef)


# --- Takipsiz düzenler: tamamen ffmpeg filtresi, Python'da kare işlemi yok ---------------------------------------

DUZENLER = ("kes", "sigdir", "orantili", "kare", "takip")
BANTLI = ("sigdir", "orantili", "kare")  # görüntü siyah zeminde bant olarak durur
# Ortadan kırpılıp bantta gösterilen en-boy oranı: orantili 4:3 (araç sığdır'dan büyük, bağlam kes'ten geniş),
# kare 1:1 (ekranın yarısından fazlası; sabit kadraj, takip yok)
KIRPMA_ORANI = {"orantili": 4 / 3, "kare": 1.0}
SIGDIR_MERKEZ_ORAN = 0.45  # sigdir'de görüntü merkezinin yükseklikteki yeri; üst bant yazıya, alt bant arayüze


def dikey_filtre(duzen: str, ust_kirp: int, boyut: tuple[int, int]) -> str:
    """`[0:v]`den `[s]` üreten dikey kadraj filtresi. kes: HUD kırpılmış görüntünün ortasından 9:16 kesim;
    sigdir: görüntü kırpılmadan genişliğe ölçeklenir, siyah zemine (merkez yüksekliğin %45'inde) yerleşir;
    orantili / kare: önce ortadan 4:3 / 1:1 kırpılır, sonra sigdir gibi yerleşir."""
    W, H = boyut
    hud = f"fps=60,crop=iw:ih-{2 * ust_kirp}:0:{ust_kirp}"
    if duzen == "kes":
        return f"[0:v]{hud},crop=trunc(ih*{W}/{H}/2)*2:ih,scale={W}:{H}:flags=lanczos,setsar=1[s]"
    if duzen in BANTLI:
        if oran := KIRPMA_ORANI.get(duzen):
            hud += f",crop='min(iw,trunc(ih*{oran:.6f}/2)*2)':ih"
        return (f"[0:v]{hud},scale={W}:-2:flags=lanczos,"
                f"pad={W}:{H}:0:trunc((oh*{SIGDIR_MERKEZ_ORAN}-ih/2)/2)*2:black,setsar=1[s]")
    raise ValueError(f"Geçersiz duzen: {duzen!r} (filtreli düzenler: kes, sigdir, orantili, kare)")


def bant_yuksekligi(duzen: str, kaynak_boyut: tuple[int, int], ust_kirp: int, genislik: int) -> int:
    """Bantlı düzende görüntü bandının yüksekliği (px, `genislik` ölçüsünde; ffmpeg scale=W:-2 yuvarlaması)."""
    kw, kh = kaynak_boyut
    kh -= 2 * ust_kirp
    if oran := KIRPMA_ORANI.get(duzen):
        kw = min(kw, int(kh * oran / 2) * 2)
    return int(genislik * kh / (kw * 2) + 0.5) * 2


def sigdir_alt_bosluk(kaynak_boyut: tuple[int, int], ust_kirp: int, boyut: tuple[int, int],
                      duzen: str = "sigdir") -> int:
    """sigdir'de altyazının alt boşluğu (ASS MarginV): görüntünün alt kenarından 40 px yukarıda kalır.
    Hesap `dikey_filtre`deki ffmpeg ölçekleme (scale=W:-2, en yakın çifte yuvarlama) ve pad ile aynıdır."""
    W, H = boyut
    h = bant_yuksekligi(duzen, kaynak_boyut, ust_kirp, W)
    ust = int((H * SIGDIR_MERKEZ_ORAN - h / 2) / 2) * 2
    return H - (ust + h) + 40
