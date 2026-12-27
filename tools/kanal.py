"""Kanal ayarları: kanal klasörünü bulur, `kanal.json`'u okur, doğrular ve varsayılanları doldurur.

Kanal klasörü önce `OYUN_VIDEO_KANAL` ortam değişkeninden, yoksa repodaki `yerel.json`'un `"kanal"` alanından gelir.
Modüller ayarları içe aktarma anında değil, çağrı anında `kanal()` / `seans_oyunu()` ile okur.
"""
from __future__ import annotations

import functools
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from tools import yollar as Y

YEREL = Path(__file__).resolve().parents[1] / "yerel.json"
SURUM = 1
ZAMAN_DESENLERI = {"nvidia": "%Y.%m.%d - %H.%M.%S", "obs": "%Y-%m-%d %H-%M-%S"}
TAKIP_SINIFLARI = {"arac": [2, 7], "kisi": [0], "hareket": None}  # COCO: car, truck / person
_VARSAYILAN_SERIT = ["#009de0", "#1e3480", "#e2001a"]
_VARSAYILAN_VURGU = "#ffc400"


class KanalHatasi(Exception):
    """Kanal ayarı eksik ya da hatalı; mesaj kullanıcıya olduğu gibi gösterilir."""


@dataclass(frozen=True)
class Oyun:
    ad: str
    klasor: Path | None = None
    steam: dict | None = None
    takip: str = "hareket"
    ust_kirp: int = 0
    aday_adlari: dict[str, str] = field(default_factory=dict)
    etiketler: list[str] = field(default_factory=list)
    hashtag: list[str] = field(default_factory=list)
    terimler: list[str] = field(default_factory=list)  # transkripte ipucu (araç/parça adları vb.)


@dataclass(frozen=True)
class Kanal:
    klasor: Path
    ad: str
    slogan: str
    logo: str
    serit: list[tuple[int, int, int]]
    vurgu: tuple[int, int, int]
    dil: str
    program: str
    mikrofon_izi: int | None
    zaman_deseni: str
    giris: bool
    bitis: bool
    varsayilan_oyun: str
    oyunlar: dict[str, Oyun]
    transkript_modeli: str = "medium"  # CUDA yokken whisper modeli
    yazi: dict | None = None  # kanal yazı stili (tools.stil); yoksa eski görünüm
    dongu: bool = False  # Shorts başı son kareye benzeyen kareye kayar (tools.dongu); Short'ta "dongu" ezer

    def _ilk(self, *adlar: str) -> Path:
        """Var olan ilk yol, hiçbiri yoksa ilki (yeni düzen); eski düzendeki kanal taşınmadan çalışır."""
        yollar = [self.klasor / ad for ad in adlar]
        return next((y for y in yollar if y.exists()), yollar[0])

    @property
    def seanslar(self) -> Path:
        return self._ilk("calisma", "seanslar")

    @property
    def muzik(self) -> Path:
        return self._ilk("malzeme/muzik", "muzik")

    @property
    def mimler(self) -> Path:
        return self._ilk("malzeme/mim", "gorseller/mim", "mimler")

    @property
    def sesler(self) -> Path:
        return self._ilk("malzeme/ses", "efektler")

    @property
    def fontlar(self) -> Path:
        return self._ilk("malzeme/font", "fontlar")

    @property
    def sozluk(self) -> Path:
        return self._ilk("malzeme/sansur.txt", "sozluk/sansur.txt")


def _renk(deger, alan: str) -> tuple[int, int, int]:
    if not isinstance(deger, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", deger):
        raise KanalHatasi(f"kanal.json: '{alan}' rengi #rrggbb biçiminde olmalı (gelen: {deger!r})")
    return tuple(int(deger[i:i + 2], 16) for i in (1, 3, 5))


def _secim(deger, alan: str, gecerli) -> None:
    if deger not in gecerli:
        izinli = ", ".join("null" if g is None else str(g) for g in gecerli)
        raise KanalHatasi(f"kanal.json: '{alan}' için {deger!r} desteklenmiyor (izinli: {izinli})")


def _oyun(ad: str, v: dict) -> Oyun:
    if not isinstance(v, dict) or not v.get("ad"):
        raise KanalHatasi(f"kanal.json: 'oyunlar.{ad}' bir nesne olmalı ve 'ad' alanı içermeli")
    takip = v.get("takip", "hareket")
    _secim(takip, f"oyunlar.{ad}.takip", list(TAKIP_SINIFLARI))
    steam = v.get("steam")
    if steam is not None and not (isinstance(steam, dict) and steam.get("kullanici") and steam.get("oyun")):
        raise KanalHatasi(f"kanal.json: 'oyunlar.{ad}.steam' {{\"kullanici\", \"oyun\"}} içermeli ya da null olmalı")
    terimler = v.get("terimler", [])
    if not (isinstance(terimler, list) and all(isinstance(t, str) and t.strip() for t in terimler)):
        raise KanalHatasi(f"kanal.json: 'oyunlar.{ad}.terimler' boş olmayan metinlerden oluşan bir liste olmalı")
    return Oyun(ad=v["ad"], klasor=Path(v["klasor"]) if v.get("klasor") else None, steam=steam, takip=takip,
                ust_kirp=int(v.get("ust_kirp", 0)), aday_adlari=dict(v.get("aday_adlari", {})),
                etiketler=list(v.get("etiketler", [])), hashtag=list(v.get("hashtag", [])),
                terimler=[t.strip() for t in terimler])


def kanal_oku(klasor: Path) -> Kanal:
    """`klasor/kanal.json`'u okur; hatalı alanda alan adını söyleyen `KanalHatasi` atar."""
    klasor = Path(klasor)
    yol = klasor / "kanal.json"
    try:
        v = json.loads(yol.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise KanalHatasi(f"kanal.json bulunamadı: {yol}") from None
    except json.JSONDecodeError as e:
        raise KanalHatasi(f"kanal.json okunamadı ({yol}): satır {e.lineno}, {e.msg}") from None
    if v.get("surum", SURUM) != SURUM:
        raise KanalHatasi(f"kanal.json: 'surum' {v.get('surum')!r}; bu motor {SURUM} sürümünü okur")
    kayit = v.get("kayit", {})
    program = kayit.get("program", "nvidia")
    _secim(program, "kayit.program", list(ZAMAN_DESENLERI))
    mik = kayit.get("mikrofon_izi")
    _secim(mik, "kayit.mikrofon_izi", [None, 1])
    renkler = v.get("renkler", {})
    serit = renkler.get("serit", _VARSAYILAN_SERIT)
    if not isinstance(serit, list) or len(serit) != 3:
        raise KanalHatasi("kanal.json: 'renkler.serit' üç renkli bir liste olmalı")
    oyunlar = {ad: _oyun(ad, o) for ad, o in (v.get("oyunlar") or {}).items()}
    if not oyunlar:
        raise KanalHatasi("kanal.json: 'oyunlar' en az bir oyun profili içermeli")
    varsayilan = v.get("varsayilan_oyun", next(iter(oyunlar)))
    tmodel = v.get("transkript_modeli", "medium")
    if not isinstance(tmodel, str) or not tmodel.strip():
        raise KanalHatasi("kanal.json: 'transkript_modeli' boş olmayan bir whisper model adı olmalı (ör. medium)")
    _secim(varsayilan, "varsayilan_oyun", list(oyunlar))
    return Kanal(klasor=klasor, ad=v.get("ad", "KANAL"), slogan=v.get("slogan", ""), logo=v.get("logo", ""),
                 serit=[_renk(r, "renkler.serit") for r in serit],
                 vurgu=_renk(renkler.get("vurgu", _VARSAYILAN_VURGU), "renkler.vurgu"),
                 dil=v.get("dil", "tr"), program=program, mikrofon_izi=mik,
                 zaman_deseni=kayit.get("zaman_deseni") or ZAMAN_DESENLERI[program],
                 giris=bool(v.get("giris", True)), bitis=bool(v.get("bitis", True)),
                 varsayilan_oyun=varsayilan, oyunlar=oyunlar, transkript_modeli=tmodel.strip(),
                 yazi=_yazi(v.get("yazi")), dongu=bool(v.get("dongu", False)))


def _yazi(y) -> dict | None:
    if y is None:
        return None
    if not isinstance(y, dict) or not all(
            isinstance(y.get(r), dict) and isinstance(y[r].get("font"), str) for r in ("ust", "alt")):
        raise KanalHatasi('kanal.json: "yazi" biçimi {"ust": {"font": "dosya.ttf"}, '
                          '"alt": {"font": "dosya.ttf", "wght": 500, "opsz": 20}}')
    return y


def kanal_klasoru() -> Path:
    ortam = os.environ.get("OYUN_VIDEO_KANAL")
    if ortam:
        return Path(ortam)
    if YEREL.exists():
        try:
            return Path(json.loads(YEREL.read_text(encoding="utf-8"))["kanal"])
        except (json.JSONDecodeError, KeyError):
            raise KanalHatasi(f"{YEREL} okunamadı; içinde {{\"kanal\": \"<klasör>\"}} olmalı") from None
    raise KanalHatasi("Kanal kurulmamış: Claude Code'da `kanal-kur` skill'iyle kanalını kur "
                      "(ya da OYUN_VIDEO_KANAL ortam değişkenini kanal klasörüne ayarla).")


@functools.cache
def kanal() -> Kanal:
    return kanal_oku(kanal_klasoru())


def oyun(ad: str | None = None) -> Oyun:
    k = kanal()
    ad = ad or k.varsayilan_oyun
    _secim(ad, "oyun", list(k.oyunlar))
    return k.oyunlar[ad]


def seans_oyunu(seans: Path) -> Oyun:
    """Seansın oyun profili (`seans/seans.json` → `"oyun"`); dosya yoksa kanalın varsayılan oyunu."""
    yol = Y.arac(Path(seans)) / "seans.json"
    return oyun(json.loads(yol.read_text(encoding="utf-8")).get("oyun") if yol.exists() else None)
