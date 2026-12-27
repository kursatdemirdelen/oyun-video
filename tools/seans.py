"""Seans klasörü: kayıtları taşır, alt klasörleri açar, envanter yazar.

Kullanım: python -m tools.seans <ad> <kaynak_klasor>
"""
from __future__ import annotations

import datetime as dt
import re
import shutil
import sys
from pathlib import Path

from tools import yollar as Y
from tools.ortak import incele, json_yaz, videolar

STEAM_KOK = Path(r"C:\Program Files (x86)\Steam\userdata")
RESIM = (".png", ".jpg", ".jpeg")
STEAM_PAY = 60  # kayıt aralığının iki yanında bu kadar sn içindeki Steam görüntüleri de alınır
_STEAM_AD = re.compile(r"^(\d{14})_\d+\.(jpe?g|png)$", re.I)


def _desen_regex(desen: str) -> str:
    """strptime deseni → dosya adının içinde aranacak regex (%Y → 4 hane, diğer %x → 2 hane)."""
    return "".join((r"\d{4}" if p == "%Y" else r"\d\d") if re.fullmatch(r"%[A-Za-z]", p) else re.escape(p)
                   for p in re.split(r"(%[A-Za-z])", desen))


def kayit_araligi(video: Path, sure: float, desen: str) -> tuple[dt.datetime, dt.datetime] | None:
    """Kayıt adındaki başlangıç zamanından (`desen`: strptime biçimi) kaydın zaman aralığı; ad desene uymazsa None."""
    m = re.search(_desen_regex(desen), Path(video).stem)
    if not m:
        return None
    try:
        bas = dt.datetime.strptime(m[0], desen)
    except ValueError:
        return None
    return bas, bas + dt.timedelta(seconds=sure)


def steam_klasoru(o) -> Path | None:
    """Oyun profilinin Steam ekran görüntüsü klasörü (`steam: {kullanici, oyun}`); profil Steam'siz ise None."""
    if not o.steam:
        return None
    return STEAM_KOK / str(o.steam["kullanici"]) / "760" / "remote" / str(o.steam["oyun"]) / "screenshots"


def steam_goruntuleri(steam: Path, araliklar: list[tuple[dt.datetime, dt.datetime]]) -> list[Path]:
    """Steam ekran görüntülerinden (ad: YYYYMMDDhhmmss_n.jpg) kayıt aralıklarına (± STEAM_PAY) düşenler."""
    pay = dt.timedelta(seconds=STEAM_PAY)
    sonuc = []
    for f in sorted(Path(steam).iterdir()) if Path(steam).is_dir() else []:
        m = _STEAM_AD.match(f.name)
        if m:
            t = dt.datetime.strptime(m[1], "%Y%m%d%H%M%S")
            if any(a - pay <= t <= b + pay for a, b in araliklar):
                sonuc.append(f)
    return sonuc


def seans_olustur(ad: str, kaynak: Path, tarih: str | None = None, steam: Path | None = None,
                  kok: Path | None = None, oyun: str | None = None) -> Path:
    """Kayıtları seans klasörüne taşır; kaynaktaki ekran görüntülerini `ekran/`'a taşır, `steam` verilirse
    kayıtların zaman aralığındaki Steam görüntülerini oraya kopyalar. `kok` verilmezse kanalın `calisma/` klasörü. `oyun` verilirse `seans.json`'a yazılır."""
    kaynak = Path(kaynak)
    kayitlar = videolar(kaynak)
    if not kayitlar:
        raise ValueError(f"Kaynakta kayıt (.mp4/.mkv) yok: {kaynak}")
    temel = f"{tarih or dt.date.today().isoformat()}_{ad}"
    from tools.kanal import kanal
    if kok is None:
        seanslar = kanal().seanslar
    else:
        seanslar = Path(kok) if Path(kok).name in ("calisma", "seanslar") else (
            Path(kok) / ("seanslar" if (Path(kok) / "seanslar").is_dir() else "calisma"))
    seans, n = seanslar / temel, 2
    while seans.exists():
        seans, n = seanslar / f"{temel}_{n}", n + 1
    seans.mkdir(parents=True)
    Y.olustur(seans)
    envanter = []
    for v in kayitlar:
        hedef = Y.kayitlar(seans) / v.name
        shutil.move(str(v), hedef)
        envanter.append(incele(hedef))
    json_yaz(Y.arac(seans) / "envanter.json", envanter)
    if oyun:
        json_yaz(Y.arac(seans) / "seans.json", {"oyun": oyun})
    for f in sorted(kaynak.iterdir()):
        if f.suffix.lower() in RESIM:
            shutil.move(str(f), Y.ekran(seans) / f.name)
    if steam:
        desen = kanal().zaman_deseni
        araliklar = [a for b in envanter if (a := kayit_araligi(b.yol, b.sure, desen))]
        for f in steam_goruntuleri(steam, araliklar):
            shutil.copy2(f, Y.ekran(seans) / f.name)
    return seans


def incele_yaz(video: Path) -> None:
    """Bir deneme kaydının ses iz sayısı, süresi ve çözünürlüğü; `mikrofon_izi` için öneri (kanal-kur skill'i)."""
    b = incele(Path(video))
    print(f"{b.yol.name}: ses izi: {b.ses_iz}, süre: {b.sure:.1f} sn, {b.genislik}x{b.yukseklik} {b.fps:g} fps")
    if b.ses_iz >= 2:
        print("öneri: mikrofon_izi: 1 (iz 0 = oyun/sohbet, iz 1 = mikrofon varsayımıyla)")
    else:
        print("öneri: mikrofon_izi: null (tek karışık ses izi)")


def main(argv: list[str]) -> None:
    if len(argv) == 2 and argv[0] == "--incele":
        incele_yaz(Path(argv[1]))
        return
    if len(argv) != 2:
        sys.exit("Kullanım: python -m tools.seans <ad> <kaynak_klasor>\n"
                 "         python -m tools.seans --incele <kayıt dosyası>")
    s = seans_olustur(argv[0], Path(argv[1]))
    print(s)
    for b in map(incele, videolar(Y.kayitlar(s))):
        mik = "var" if b.ses_iz >= 2 else "YOK"
        print(f"  {b.yol.name}: {b.sure / 60:.1f} dk, {b.genislik}x{b.yukseklik} {b.fps:g} fps, mikrofon izi {mik}")


if __name__ == "__main__":
    main(sys.argv[1:])
