"""Mim önerisi: kanal kataloglarındaki `kelime` alanlarını Short'ların konuşmasında arar.

Görsel/video mimler `malzeme/mim/katalog.json` (`{"mimler": [{"dosya", "tur", "olay", "kelime"}]}`), sesler
`malzeme/ses/katalog.json` (`sesler.{ad}.kelime`). Eşleşme `tools.kelimeler.eslesen` ile (ek ve büyük/küçük harf
önemsiz). `"kullanma": true` olan kayıt önerilmez. Hiçbir dosyayı değiştirmez; seçimi kullanıcı yapar.
Uzun videoda zaman, kanal girişi dahil videodaki saniyedir (derlemeyle aynı kırpılmış parça listesi).

    python -m tools.mim oner <seans> [--short AD | --uzun]
"""
from __future__ import annotations

import sys
from pathlib import Path

from tools.kelimeler import kelimeleri_oku
from tools.ortak import json_oku
from tools.cizelge import cizelge_yerlesimi
from tools.kelimeler import eslesen


def _ses_katalogu() -> dict:
    """Dosyası duran sesler (örnek katalogdan kalan boş kayıtlar önerilmez)."""
    from tools.efekt_ses import efekt_klasoru, katalog
    return {ad: s for ad, s in katalog().get("sesler", {}).items() if (efekt_klasoru() / s.get("dosya", "")).is_file()}


def _kaynaklar() -> list[dict]:
    """Kelimesi olan ve dosyası duran mimler + kelimesi olan sesler; `kullanma` işaretliler dışarıda."""
    from tools.kanal import kanal
    yol = kanal().mimler / "katalog.json"
    mimler = json_oku(yol).get("mimler", []) if yol.exists() else []
    sonuc = [{"kaynak": m["dosya"], "tur": m.get("tur", "gorsel"), "olay": m.get("olay", []), "kelime": m["kelime"]}
             for m in mimler if m.get("kelime") and not m.get("kullanma") and (kanal().mimler / m["dosya"]).exists()]
    sonuc += [{"kaynak": ad, "tur": "ses", "olay": s.get("olay", []), "kelime": s["kelime"]}
              for ad, s in _ses_katalogu().items() if s.get("kelime") and not s.get("kullanma")]
    return sonuc


UZUN = "Uzun video"
TEKRAR_SN = 5.0  # aynı mimin art arda eşleşmeleri tek öneri


def oneriler(seans: Path, short: str | None = None, uzun: bool | None = None) -> list[dict]:
    """Uzun videonun ve Short'ların parçalarında kelimesi geçen mim/sesler, çizelge zamanına göre sıralı.
    `short` verilirse yalnız o Short, `uzun=True` ise yalnız uzun video; ikisi de yoksa hepsi.
    Öğe: {short (Short adı ya da UZUN), video, zaman (kaynak sn), cizelge (video içi sn), kelime, kaynak, tur, olay}."""
    from tools.kurgu import MARKA_VARSAYILAN
    from tools.marka_video import GIRIS_SN
    from tools.plan import derleme_parcalari
    seans = Path(seans)
    plan = json_oku(seans / "kurgu.json")
    gruplar = []  # (ad, parçalar, videodaki başlangıç)
    if uzun or (uzun is None and short is None):
        if plan.get("derleme"):
            gruplar.append((UZUN, derleme_parcalari(plan, seans), GIRIS_SN if plan.get("giris", MARKA_VARSAYILAN) else 0.0))
    if not uzun:
        shortlar = plan.get("shorts", [])
        if short is not None:
            shortlar = [s for s in shortlar if s["ad"] == short]
            if not shortlar:
                raise ValueError(f"Short yok: {short}")
        gruplar += [(s["ad"], s["parcalar"], 0.0) for s in shortlar]
    kaynaklar = _kaynaklar()
    sonuc = []
    for ad, parcalar, kayma in gruplar:
        yerlesim, _ = cizelge_yerlesimi(parcalar)
        for video in {p["video"] for p in parcalar}:
            stem = Path(video).stem
            kel = [k for iz in (0, 1) for k in kelimeleri_oku(seans, stem, iz)]
            for kay in kaynaklar:
                for k in eslesen(kel, kay["kelime"]):
                    for p, t0, kat in yerlesim:
                        bas = float(p["bas"])
                        if p["video"] == video and bas <= k.bas < bas + float(p["sure"]):
                            sonuc.append({"short": ad, "video": video, "zaman": k.bas,
                                          "cizelge": round(kayma + t0 + (k.bas - bas) * kat, 2), "kelime": k.metin,
                                          "kaynak": kay["kaynak"], "tur": kay["tur"], "olay": kay["olay"]})
                            break
    sonuc.sort(key=lambda x: (x["short"] != UZUN, x["short"], x["cizelge"], x["kaynak"]))
    son: dict[tuple[str, str], float] = {}
    tek = []
    for x in sonuc:  # aynı mim aynı videoda TEKRAR_SN içinde yeniden geçerse ilki yeter
        anahtar = (x["short"], x["kaynak"])
        if x["cizelge"] - son.get(anahtar, -1e9) >= TEKRAR_SN:
            tek.append(x)
        son[anahtar] = x["cizelge"]
    return tek


if __name__ == "__main__":
    kullanim = "Kullanım: python -m tools.mim oner <seans> [--short AD | --uzun]"
    if len(sys.argv) < 3 or sys.argv[1] != "oner":
        sys.exit(kullanim)
    if "--short" in sys.argv and sys.argv.index("--short") + 1 >= len(sys.argv):
        sys.exit(kullanim)
    ad = sys.argv[sys.argv.index("--short") + 1] if "--short" in sys.argv else None
    try:
        satirlar = oneriler(Path(sys.argv[2]), ad, True if "--uzun" in sys.argv else None)
    except ValueError as e:
        sys.exit(str(e))
    for x in satirlar:
        dk = f"{int(x['cizelge'] // 60)}:{x['cizelge'] % 60:05.2f}" if x["short"] == UZUN else f"{x['cizelge']:6.2f} sn"
        print(f"{x['short']} · {dk} (kayıt {x['zaman']:.2f}) · \"{x['kelime']}\" → "
              f"{x['kaynak']} [{x['tur']}; {', '.join(x['olay'])}]")
    if not satirlar:
        print("Öneri yok.")
