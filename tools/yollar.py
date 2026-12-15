"""Seans klasör düzeni: kullanıcının açtığı klasörler iş sırasıyla numaralı, aracın iç dosyaları `.arac/` altında.

    <seans>/
    ├── 1 - Kayıtlar/            ham videolar; Ekran görüntüleri/ (Steam)
    ├── 2 - Seçim/               adaylar.md, önizlemeler, taslak/ Shorts, kesimler.jpg
    ├── 3 - Yükle/               Uzun video/ (video + kapak), Shorts/<ad>/ (video + kapak), yayın metinleri.md
    ├── 4 - Resolve/             DaVinci Resolve paketi
    ├── kurgu.json               kurgu planı
    ├── altyazi_duzelt.txt       elle düzeltilecek altyazı (varsa)
    └── .arac/                   transkript, analiz, süreler, envanter, yedekler (gizli)

Eski düzendeki (kayitlar/, analiz/, onizleme/, cikti/, resolve/ ...) bir seansı taşımak için:
    python -m tools.yollar tasi <seans> [<seans> ...]
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

KAYIT = "1 - Kayıtlar"
EKRAN = "Ekran görüntüleri"
SECIM = "2 - Seçim"
YUKLE = "3 - Yükle"
UZUN = "Uzun video"
SHORTS = "Shorts"
RESOLVE = "4 - Resolve"
PARCA = "parca"  # .arac/ altında: uzun video parça önbelleği (tools.onbellek)
ARAC = ".arac"
YAYIN = "yayın metinleri.md"


def kayitlar(seans: Path) -> Path:
    return Path(seans) / KAYIT


def ekran(seans: Path) -> Path:
    return kayitlar(seans) / EKRAN


def secim(seans: Path) -> Path:
    return Path(seans) / SECIM


def taslak(seans: Path) -> Path:
    return secim(seans) / "taslak"


def yukle(seans: Path) -> Path:
    return Path(seans) / YUKLE


def uzun(seans: Path) -> Path:
    return yukle(seans) / UZUN


def short(seans: Path, ad: str) -> Path:
    return yukle(seans) / SHORTS / dosya_adi(ad)


def dosya_adi(s: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip(" .") or "video"


def resolve(seans: Path) -> Path:
    return Path(seans) / RESOLVE


def arac(seans: Path) -> Path:
    return Path(seans) / ARAC


def gizle(yol: Path) -> None:
    """Windows'ta klasörü gizli yapar (başka sistemlerde nokta ile başlayan ad zaten gizli)."""
    if sys.platform == "win32" and yol.exists():
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(str(yol), 0x2)  # FILE_ATTRIBUTE_HIDDEN


def olustur(seans: Path) -> None:
    """Seansın klasörlerini açar; `.arac/` gizli."""
    for k in (kayitlar(seans), ekran(seans), secim(seans), yukle(seans), arac(seans)):
        k.mkdir(parents=True, exist_ok=True)
    gizle(arac(seans))


def _tasi(kaynak: Path, hedef: Path) -> None:
    if not kaynak.exists():
        return
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if kaynak.is_dir() and hedef.is_dir():  # içeriği birleştir
        for f in list(kaynak.iterdir()):
            _tasi(f, hedef / f.name)
        kaynak.rmdir()
        return
    if hedef.exists():
        raise FileExistsError(f"Hedef zaten var: {hedef}")
    shutil.move(str(kaynak), str(hedef))


def tasi(seans: Path) -> list[str]:
    """Eski düzendeki seansı yeni düzene taşır (hiçbir dosya silinmez). Yapılanları döner."""
    from tools.ortak import json_oku
    s = Path(seans)
    yapilan: list[str] = []

    def t(kaynak: Path, hedef: Path) -> None:
        if kaynak.exists():
            _tasi(kaynak, hedef)
            yapilan.append(f"{kaynak.relative_to(s)} → {hedef.relative_to(s)}")

    t(s / "kayitlar", kayitlar(s))
    t(s / "ekran", ekran(s))
    t(s / "analiz", arac(s))
    for ad in ("envanter.json", "sureler.json", "seans.json", "duzeltme.json"):
        t(s / ad, arac(s) / ad)
    for f in sorted(s.glob("kurgu_*.json")) + sorted(s.glob("resolve_eski_*")):
        t(f, arac(s) / "yedek" / f.name)
    t(s / "onizleme", secim(s))
    c = s / "cikti"
    if c.is_dir():
        t(c / "taslak", taslak(s))
        for f in sorted(c.glob("onizleme_720p*")) + [c / "kesimler.jpg"]:
            t(f, secim(s) / f.name)
        t(c / "1 - Uzun video", uzun(s))
        t(c / "2 - Shorts", yukle(s) / SHORTS)
        t(c / "yayin metinleri.md", yukle(s) / YAYIN)
        for f in sorted(c.glob("kapak_short_*.jpg")):
            t(f, yukle(s) / SHORTS / f.stem.removeprefix("kapak_short_") / "kapak.jpg")
        for f in sorted(c.glob("short_*.mp4")):
            ad = f.stem.removeprefix("short_")
            t(f, yukle(s) / SHORTS / ad / f"{ad}.mp4")
        t(c / "kapak.jpg", uzun(s) / "kapak.jpg")
        plan = json_oku(s / "kurgu.json") if (s / "kurgu.json").exists() else {}
        if plan.get("baslik"):
            for f in sorted(c.glob(f"{dosya_adi(plan['baslik'])}*.mp4")):
                t(f, uzun(s) / f.name)
        if not any(c.iterdir()):
            c.rmdir()
        else:
            yapilan.append(f"UYARI: cikti/ içinde taşınmayan dosyalar kaldı: {', '.join(x.name for x in c.iterdir())}")
    t(s / "resolve", resolve(s))
    if (s / "yayin.md").exists():  # elle düzenlenmiş yayın metni asıl metindir; otomatik taslak yedeğe
        t(s / "yayin.md", yukle(s) / YAYIN)
        t(s / "yayin_taslak.md", arac(s) / "yedek" / "yayin_taslak.md")
    elif (yukle(s) / YAYIN).exists():
        t(s / "yayin_taslak.md", arac(s) / "yedek" / "yayin_taslak.md")
    else:
        t(s / "yayin_taslak.md", yukle(s) / YAYIN)
    olustur(s)
    return yapilan


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "tasi":
        sys.exit(__doc__)
    for a in sys.argv[2:]:
        print(f"# {a}")
        for satir in tasi(Path(a)):
            print(satir)
