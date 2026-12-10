"""Döngü noktası: Short tekrar başladığında kesik fark edilmesin diye ilk parçanın başı, son kareye en çok benzeyen
kareye kaydırılır (bitiş yerinde kalır). `kanal.json`'da `"dongu": true` ya da Short'ta `"dongu": true/false`."""
import subprocess
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.ortak import FF, incele

KARE = (64, 36)  # karşılaştırma boyutu: kaba yapı yeter, gürültü ve yazı ayrıntısı elenir
ARAMA_SN = 2.0  # başın en çok kayacağı süre
EN_AZ_SN = 5.0  # kaydırma sonrası ilk parçanın en kısa süresi


def _kareler(kaynak: Path, bas: float, sure: float | None = None, adet: int | None = None) -> np.ndarray:
    w, h = KARE
    sinir = ["-t", f"{sure:.4f}"] if sure is not None else ["-frames:v", str(adet or 1)]
    r = subprocess.run([FF, "-v", "error", "-ss", f"{bas:.4f}", "-i", str(kaynak), *sinir, "-an",
                        "-vf", f"scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, h, w).astype(np.float32)


def dongu_bas(kaynak: Path, bas: float, sure: float, arama: float = ARAMA_SN) -> float:
    """[bas, bas+arama] içinde, bas+sure'deki son kareye en çok benzeyen karenin zamanı."""
    return round(_en_benzer(Path(kaynak), bas, arama, Path(kaynak), bas + sure), 3)


def dongu_uygula(parcalar: list[dict], seans: Path, arama: float = ARAMA_SN, en_az: float = EN_AZ_SN) -> list[dict]:
    """İlk parçanın başını döngü noktasına kaydırır; diğer parçalar ve girdi listesi değişmez."""
    if not parcalar:
        return parcalar
    ilk, son = parcalar[0], parcalar[-1]
    arama = min(arama, float(ilk["sure"]) - en_az)
    if arama <= 0 or ilk.get("yavas") or son.get("yavas"):
        return parcalar
    kayit = Y.kayitlar(Path(seans))
    yeni_bas = _en_benzer(kayit / ilk["video"], float(ilk["bas"]), arama,
                          kayit / son["video"], float(son["bas"]) + float(son["sure"]))
    kayma = yeni_bas - float(ilk["bas"])
    return [{**ilk, "bas": round(yeni_bas, 3), "sure": round(float(ilk["sure"]) - kayma, 3)}, *parcalar[1:]]


def _en_benzer(bas_kaynak: Path, bas: float, arama: float, son_kaynak: Path, bitis: float) -> float:
    """bas_kaynak'ta [bas, bas+arama] aralığında, son_kaynak'ın bitis anındaki son kareye en yakın karenin zamanı."""
    fps_son = incele(son_kaynak).fps or 60.0
    son = _kareler(son_kaynak, max(0.0, bitis - 1.0 / fps_son), adet=1)
    fps = incele(bas_kaynak).fps or 60.0
    adaylar = _kareler(bas_kaynak, bas, sure=arama + 0.5 / fps)
    if not len(son) or not len(adaylar):
        return bas
    fark = ((adaylar - son[-1]) ** 2).mean(axis=(1, 2))
    return bas + min(int(np.argmin(fark)) / fps, arama)
