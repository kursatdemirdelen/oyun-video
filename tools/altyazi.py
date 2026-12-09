"""Kelime kelime vurgulu replik alt yazısı (ASS). Yalnızca gerçek transkript kullanılır.

Dikeyde kanal stili (tools.stil) varsa iOS tarzı: Inter Medium, kontursuz, konuşulan kelime tam beyaz, diğerleri
%60 beyaz; her ifadenin arkasına buzlu cam kutu (`alt_kutulari`) çizilir. Yoksa eski görünüm (Arial, kalın kontur,
sarı vurgu).
"""
from __future__ import annotations

from pathlib import Path

from tools.ortak import Kelime
from tools.sansur import sansurlenecek, yildizla

BOSLUK_SN = 0.8
UZATMA_SN = 0.3
SARI, BEYAZ = r"{\c&H00FFFF&}", r"{\c&HFFFFFF&}"
TAM, SOLUK = r"{\1a&H00&}", r"{\1a&H66&}"  # iOS vurgusu: tam beyaz / %60 beyaz
STIL_PUNTO = 72  # dikey (1080 genişlik) iOS altyazı puntosu (libass: satır yüksekliği; harf ~60 px em)
STIL_EM = 1.21  # libass puntosu / font em boyu (Inter ascender+descender)


def _zaman(t: float) -> str:
    cs = int(round(max(t, 0) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _stil(dikey: bool) -> str | None:
    """Dikeyde kanal stili aktifse altyazı fontunun aile adı."""
    if not dikey:
        return None
    from tools.stil import font_ailesi, stil_aktif, stil_fontu
    return font_ailesi(stil_fontu("alt")) if stil_aktif() else None


def _baslik(dikey: bool, alt_bosluk: int | None = None, aile: str | None = None) -> str:
    W, H = (1080, 1920) if dikey else (2560, 1440)
    boy, kenar, alt = (84, 6, 560) if dikey else (96, 7, 110)
    alt = alt if alt_bosluk is None else alt_bosluk
    if aile:  # iOS: kontursuz, kalın değil (ağırlık fontun kendisinde)
        stil = f"Style: Replik,{aile},{STIL_PUNTO},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,2,60,60,{alt},1"
    else:
        stil = (f"Style: Replik,Arial,{boy},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,"
                f"-1,0,0,0,100,100,0,0,1,{kenar},0,2,60,60,{alt},1")
    return ("[Script Info]\nScriptType: v4.00+\n"
            f"PlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"{stil}\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")


def _ifadeler(kelimeler: list[Kelime], satir_max: int) -> list[list[list[Kelime]]]:
    """Kelimeleri ifadelere (en fazla 2 satır) böler: ifade = satır listesi."""
    ifadeler: list[list[list[Kelime]]] = []
    for k in kelimeler:
        ifade = ifadeler[-1] if ifadeler else None
        if ifade is None or k.bas - ifade[-1][-1].son > BOSLUK_SN:
            ifadeler.append([[k]])
            continue
        satir = ifade[-1]
        if len(" ".join(x.metin for x in satir + [k])) <= satir_max:
            satir.append(k)
        elif len(ifade) < 2:
            ifade.append([k])
        else:
            ifadeler.append([[k]])
    return ifadeler


def _hazirla(kelimeler: list[Kelime], bas: float, sure: float, dikey: bool,
             sansur: list[str] | None) -> list[list[list[Kelime]]]:
    """Aralıktaki kelimeler (sansürlü, parça zamanına kaydırılmış) → ifadeler."""
    kotu = {id(k) for k in sansurlenecek(kelimeler, sansur)} if sansur else set()
    secili = []
    for k in sorted(kelimeler, key=lambda x: x.bas):
        if bas <= k.bas < bas + sure:
            metin = yildizla(k.metin) if id(k) in kotu else k.metin
            secili.append(Kelime(metin, k.bas - bas, min(k.son, bas + sure) - bas, k.iz))
    return _ifadeler(secili, 28 if dikey else 42)


def _ifade_sonu(ifadeler, n: int, sure: float) -> float:
    son = ifadeler[n][-1][-1]
    sonraki = ifadeler[n + 1][0][0].bas if n + 1 < len(ifadeler) else sure
    return min(son.son + UZATMA_SN, sonraki, sure)


def ass_yaz(kelimeler: list[Kelime], bas: float, sure: float, yol: Path, dikey: bool,
            sansur: list[str] | None, alt_bosluk: int | None = None) -> Path:
    aile = _stil(dikey)
    ifadeler = _hazirla(kelimeler, bas, sure, dikey, sansur)
    olaylar = []
    for n, ifade in enumerate(ifadeler):
        duz = [k for satir in ifade for k in satir]
        for i, k in enumerate(duz):
            bitis = duz[i + 1].bas if i + 1 < len(duz) else _ifade_sonu(ifadeler, n, sure)
            if aile:
                metin = SOLUK + r"\N".join(" ".join((TAM + x.metin + SOLUK) if x is k else x.metin for x in satir)
                                           for satir in ifade)
            else:
                metin = r"\N".join(" ".join((SARI + x.metin + BEYAZ) if x is k else x.metin for x in satir)
                                   for satir in ifade)
            olaylar.append(f"Dialogue: 0,{_zaman(k.bas)},{_zaman(bitis)},Replik,,0,0,0,,{metin}")
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(_baslik(dikey, alt_bosluk, aile) + "\n".join(olaylar) + "\n", encoding="utf-8")
    return yol


def alt_kutulari(kelimeler: list[Kelime], bas: float, sure: float, sansur: list[str] | None,
                 alt_bosluk: int) -> list[tuple[float, float, tuple[int, int, int, int]]]:
    """Dikey iOS altyazısında her ifadenin buzlu cam kutusu: (başlangıç, bitiş, (x0, y0, x1, y1)) 1080x1920
    ölçüsünde. Yerleşim ASS ile aynı: alttan `alt_bosluk`, yatayda ortalı, satır yüksekliği = libass puntosu,
    harf genişliği em = punto / 1.21."""
    from PIL import ImageFont

    from tools.stil import CAM_DOLGU, stil_fontu
    f = ImageFont.truetype(str(stil_fontu("alt")), round(STIL_PUNTO / STIL_EM))
    px, py = CAM_DOLGU["alt"]
    ifadeler = _hazirla(kelimeler, bas, sure, True, sansur)
    kutular = []
    for n, ifade in enumerate(ifadeler):
        w = max(f.getlength(" ".join(x.metin for x in satir)) for satir in ifade)
        alt = 1920 - alt_bosluk
        ust = alt - len(ifade) * STIL_PUNTO
        kutu = (round(540 - w / 2 - px), round(ust - py), round(540 + w / 2 + px), round(alt + py))
        kutular.append((ifade[0][0].bas, _ifade_sonu(ifadeler, n, sure), kutu))
    return kutular
