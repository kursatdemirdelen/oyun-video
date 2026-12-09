"""Kelime kelime vurgulu replik alt yazısı (ASS). Yalnızca gerçek transkript kullanılır."""
from __future__ import annotations

from pathlib import Path

from tools.ortak import Kelime
from tools.sansur import sansurlenecek, yildizla

BOSLUK_SN = 0.8
UZATMA_SN = 0.3
SARI, BEYAZ = r"{\c&H00FFFF&}", r"{\c&HFFFFFF&}"


def _zaman(t: float) -> str:
    cs = int(round(max(t, 0) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _baslik(dikey: bool, alt_bosluk: int | None = None) -> str:
    W, H = (1080, 1920) if dikey else (2560, 1440)
    boy, kenar, alt = (84, 6, 560) if dikey else (96, 7, 110)
    alt = alt if alt_bosluk is None else alt_bosluk
    return ("[Script Info]\nScriptType: v4.00+\n"
            f"PlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Replik,Arial,{boy},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,"
            f"-1,0,0,0,100,100,0,0,1,{kenar},0,2,60,60,{alt},1\n\n"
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


def ass_yaz(kelimeler: list[Kelime], bas: float, sure: float, yol: Path, dikey: bool,
            sansur: list[str] | None, alt_bosluk: int | None = None) -> Path:
    satir_max = 28 if dikey else 42
    kotu = {id(k) for k in sansurlenecek(kelimeler, sansur)} if sansur else set()
    secili = []
    for k in sorted(kelimeler, key=lambda x: x.bas):
        if bas <= k.bas < bas + sure:
            metin = yildizla(k.metin) if id(k) in kotu else k.metin
            secili.append(Kelime(metin, k.bas - bas, min(k.son, bas + sure) - bas, k.iz))
    ifadeler = _ifadeler(secili, satir_max)
    olaylar = []
    for n, ifade in enumerate(ifadeler):
        duz = [k for satir in ifade for k in satir]
        sonraki = ifadeler[n + 1][0][0].bas if n + 1 < len(ifadeler) else sure
        for i, k in enumerate(duz):
            bitis = duz[i + 1].bas if i + 1 < len(duz) else min(k.son + UZATMA_SN, sonraki, sure)
            metin = r"\N".join(" ".join((SARI + x.metin + BEYAZ) if x is k else x.metin for x in satir)
                               for satir in ifade)
            olaylar.append(f"Dialogue: 0,{_zaman(k.bas)},{_zaman(bitis)},Replik,,0,0,0,,{metin}")
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(_baslik(dikey, alt_bosluk) + "\n".join(olaylar) + "\n", encoding="utf-8")
    return yol
