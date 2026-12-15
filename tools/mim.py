"""Mim önerisi: kanal kataloglarındaki `kelime` alanlarını Short'ların konuşmasında arar.

Görsel/video mimler `gorseller/mim/katalog.json` (`{"mimler": [{"dosya", "tur", "olay", "kelime"}]}`), sesler
`efektler/katalog.json` (`sesler.{ad}.kelime`). Eşleşme `tools.kelimeler.eslesen` ile (ek ve büyük/küçük harf
önemsiz). `"kullanma": true` olan kayıt önerilmez. Hiçbir dosyayı değiştirmez; seçimi kullanıcı yapar.

    python -m tools.mim oner <seans> [--short AD]
"""
from __future__ import annotations

import sys
from pathlib import Path

from tools.kelimeler import kelimeleri_oku
from tools.ortak import json_oku
from tools.cizelge import cizelge_yerlesimi
from tools.kelimeler import eslesen


def _ses_katalogu() -> dict:
    from tools.efekt_ses import katalog
    return katalog().get("sesler", {})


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


def oneriler(seans: Path, short: str | None = None) -> list[dict]:
    """Short(lar)ın parçalarında kelimesi geçen mim/sesler, çizelge zamanına göre sıralı.
    Öğe: {short, video, zaman (kaynak sn), cizelge (Short içi sn), kelime, kaynak, tur, olay}."""
    seans = Path(seans)
    shortlar = json_oku(seans / "kurgu.json").get("shorts", [])
    if short is not None:
        shortlar = [s for s in shortlar if s["ad"] == short]
        if not shortlar:
            raise ValueError(f"Short yok: {short}")
    kaynaklar = _kaynaklar()
    sonuc = []
    for s in shortlar:
        yerlesim, _ = cizelge_yerlesimi(s["parcalar"])
        for video in {p["video"] for p in s["parcalar"]}:
            stem = Path(video).stem
            kel = [k for iz in (0, 1) for k in kelimeleri_oku(seans, stem, iz)]
            for kay in kaynaklar:
                for k in eslesen(kel, kay["kelime"]):
                    for p, t0, kat in yerlesim:
                        bas = float(p["bas"])
                        if p["video"] == video and bas <= k.bas < bas + float(p["sure"]):
                            sonuc.append({"short": s["ad"], "video": video, "zaman": k.bas,
                                          "cizelge": round(t0 + (k.bas - bas) * kat, 2), "kelime": k.metin,
                                          "kaynak": kay["kaynak"], "tur": kay["tur"], "olay": kay["olay"]})
                            break
    return sorted(sonuc, key=lambda x: (x["short"], x["cizelge"], x["kaynak"]))


if __name__ == "__main__":
    kullanim = "Kullanım: python -m tools.mim oner <seans> [--short AD]"
    if len(sys.argv) < 3 or sys.argv[1] != "oner":
        sys.exit(kullanim)
    if "--short" in sys.argv and sys.argv.index("--short") + 1 >= len(sys.argv):
        sys.exit(kullanim)
    ad = sys.argv[sys.argv.index("--short") + 1] if "--short" in sys.argv else None
    try:
        satirlar = oneriler(Path(sys.argv[2]), ad)
    except ValueError as e:
        sys.exit(str(e))
    for x in satirlar:
        print(f"{x['short']} · {x['cizelge']:6.2f} sn (kayıt {x['zaman']:.2f}) · \"{x['kelime']}\" → "
              f"{x['kaynak']} [{x['tur']}; {', '.join(x['olay'])}]")
    if not satirlar:
        print("Öneri yok.")
