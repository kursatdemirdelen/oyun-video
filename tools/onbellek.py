"""Uzun video parçalarının önbelleği (`<seans>/.arac/parca/`): ffmpeg'e giden komut ve girdiler aynıysa parça yeniden
kodlanmaz. Ad, komutun kendisinden çıktığı için plan, altyazı, efekt, ayar ya da kod değişikliği kendiliğinden yeni
parça üretir. Klasör her an silinebilir."""
from __future__ import annotations

import hashlib
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Callable

from tools.ortak import FF

ESKI_GUN = 14  # başka seansların bu kadar gündür kullanılmayan önbelleği silinir


def _icerik(yol: Path) -> str:
    with open(yol, "rb") as d:
        return hashlib.file_digest(d, "sha1").hexdigest()


def _damga(yol: Path) -> str:
    s = yol.stat()
    return f"{yol}|{s.st_size}|{s.st_mtime_ns}"


def komut_anahtari(args: list, gecici: Path | None = None, ad: str = "") -> str:
    """ffmpeg argümanlarının özeti. `gecici`deki `ad.`/`ad_` ile başlayan ara dosyalar adlarıyla değil içerikleriyle,
    diğer girdi dosyaları yol + boyut + değişme zamanıyla sayılır."""
    ara = {}
    if gecici:
        gecici = Path(gecici)
        ara = {f.name: _icerik(f) for f in gecici.iterdir() if f.is_file() and f.name.startswith((f"{ad}.", f"{ad}_"))}
    h = hashlib.sha1(_damga(Path(FF)).encode())
    onceki = ""
    for a in map(str, args):
        if onceki == "-i" and Path(a).is_file():
            p = Path(a)
            a = _icerik(p) if gecici and p.parent == gecici else _damga(p)
        else:
            for dosya in sorted(ara, key=len, reverse=True):
                a = a.replace(dosya, ara[dosya])
        h.update(a.encode("utf-8") + b"\0")
        onceki = a
    return h.hexdigest()


class Onbellek:
    def __init__(self, klasor: Path):
        self.klasor = Path(klasor)
        self.klasor.mkdir(parents=True, exist_ok=True)
        self.kullanilan: set[str] = set()
        self.yeni = 0

    def al(self, anahtar: str, uret: Callable[[Path], object]) -> Path:
        """Anahtarın klibi; yoksa `uret(yol)` yazar. Yarım kalan üretim önbelleğe girmez."""
        hedef = self.klasor / f"{anahtar}.mov"
        self.kullanilan.add(hedef.name)
        if not hedef.exists():
            gecici = self.klasor / f"yarim_{uuid.uuid4().hex}.mov"
            try:
                uret(gecici)
                os.replace(gecici, hedef)
            finally:
                gecici.unlink(missing_ok=True)
            self.yeni += 1
        return hedef

    def temizle(self) -> None:
        """Bu üretimde kullanılmayan klipleri siler (video bitince çağrılır)."""
        for f in self.klasor.glob("*.mov"):
            if f.name not in self.kullanilan:
                f.unlink(missing_ok=True)
        os.utime(self.klasor)


def eskileri_sil(seanslar: Path, haric: Path, gun: float = ESKI_GUN) -> None:
    """`haric` dışındaki seansların `gun` gündür kullanılmayan önbellek klasörlerini siler."""
    from tools import yollar as Y
    for k in Path(seanslar).glob(f"*/{Y.ARAC}/{Y.PARCA}/*"):
        if k.is_dir() and Path(haric) not in k.parents and time.time() - k.stat().st_mtime > gun * 86400:
            shutil.rmtree(k, ignore_errors=True)
