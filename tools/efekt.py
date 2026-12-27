"""Kurgu efektleri: ses efekti, yakınlaşma, zamanlı görsel ve tekrar yazısı.

`kurgu.json`'daki üst düzey `efektler` listesi kaydın kendi zamanını kullanır (`video`, `zaman` kaynak sn), böylece
aynı efekt derlemede de Short'ta da, sessizlik kısaltması ya da sıra değişse de yerinde kalır. Efekt, zamanı bir
parçanın içine düşen her çıktıda uygulanır (`yalniz`: "derleme" / "shorts" ile sınırlanır).

    {"video": "...mp4", "zaman": 175.2, "tur": "ses", "ses": "hihiha"}            # kanal malzeme/ses/katalog.json
    {"video": "...mp4", "zaman": 175.2, "tur": "zoom", "sure": 0.8, "oran": 1.25}
    # zoom'a isteğe bağlı "merkez": [x, y] (çıktı karesine oranla 0–1; varsayılan orta)
    {"video": "...mp4", "zaman": 590.0, "tur": "gorsel", "dosya": "eclipse.jpg", "konum": "sag_alt",
     "giris": "pop", "sure": 2.0}                                              # giris: pop/kay/sars/yay/yok
    {"video": "...mp4", "zaman": 176.0, "tur": "tekrar", "kelime": "hop"}           # transkriptteki tekrar dizisi
    {"video": "...mp4", "zaman": 437.6, "tur": "donma", "kelime": "kitap gibi"}     # kare donar, ses susar, tek kelime

Ses efekti katalogdan okunur: kesim (`bas`, `sure`), yükseklik (`lufs` → hedef LUFS'e getirilir, üstüne `seviye`).
Türün varsayılanları (fon/konuşma kısma, yumuşatma) burada sabittir. `kapat: true`: ses bir küfrü kapatır; o kelimenin
bipi çalmaz (susturma kalır), ses kelimeden 0,05 sn önce başlar.
"""
from __future__ import annotations

import re
from pathlib import Path

from tools import yollar as Y
from tools.efekt_gorsel import GIRISLER, KONUMLAR, ZOOM_VARSAYILAN
from tools.efekt_ses import EfektHatasi, FPS, ses_bilgisi
from tools.kanal import kanal
from tools.ortak import Kelime
from tools.sansur import normalize
from tools.kelimeler import kayit_kelimeleri

TURLER = ("ses", "zoom", "gorsel", "tekrar", "donma")
KAPAT_ONCE = 0.05  # sn: küfrü kapatan ses kelimeden bu kadar önce başlar


DONMA_SN, DONMA_EN_COK = 0.7, 2.0  # sn: donma süresi (varsayılan, en çok); video bu kadar uzar

TEKRAR_ARALIK = 1.6  # sn: bir tekrar dizisinde iki söyleyiş arası en fazla
TEKRAR_EN_AZ = 3


def _kok(metin: str) -> str:
    return normalize(re.split(r"['’`]", metin, maxsplit=1)[0])


# --- katalog -------------------------------------------------------------------------------------------------


# --- doğrulama -----------------------------------------------------------------------------------------------

def efektleri_dogrula(efektler: list, seans: Path) -> None:
    """Efekt listesini doğrular; hatada alanı söyleyen EfektHatasi."""
    kayitlar = {p.name for p in (Y.kayitlar(Path(seans))).glob("*")}
    if not isinstance(efektler, list):
        raise EfektHatasi("'efektler' liste olmalı")
    for i, e in enumerate(efektler):
        ad = f"efektler[{i}]"
        if not isinstance(e, dict):
            raise EfektHatasi(f"{ad}: nesne olmalı")
        if e.get("tur") not in TURLER:
            raise EfektHatasi(f"{ad}: tur {e.get('tur')!r} geçersiz ({', '.join(TURLER)})")
        if e.get("video") not in kayitlar:
            raise EfektHatasi(f"{ad}: kayıt yok: {e.get('video')!r}")
        if not isinstance(e.get("zaman"), (int, float)) or isinstance(e.get("zaman"), bool) or e["zaman"] < 0:
            raise EfektHatasi(f"{ad}: 'zaman' (kaynak sn) sayı olmalı")
        if e.get("yalniz") not in (None, "derleme", "shorts"):
            raise EfektHatasi(f"{ad}: yalniz 'derleme' ya da 'shorts' olmalı")
        if e["tur"] == "ses":
            b = ses_bilgisi(e)
            if not b["dosya"].exists():
                raise EfektHatasi(f"{ad}: ses dosyası yok: {b['dosya']}")
            if b["sure"] <= 0:
                raise EfektHatasi(f"{ad}: ses süresi 0")
        elif e["tur"] == "gorsel":
            if not e.get("dosya") or not (kanal().mimler / e["dosya"]).exists():
                raise EfektHatasi(f"{ad}: görsel yok: malzeme/mim/{e.get('dosya')}")
            if e.get("konum", "sag_alt") not in KONUMLAR:
                raise EfektHatasi(f"{ad}: konum {e.get('konum')!r} geçersiz ({', '.join(KONUMLAR)})")
            if e.get("giris", "pop") not in GIRISLER:
                raise EfektHatasi(f"{ad}: giris {e.get('giris')!r} geçersiz ({', '.join(GIRISLER)})")
        elif e["tur"] == "zoom":
            if float(e.get("oran", ZOOM_VARSAYILAN[1])) <= 1:
                raise EfektHatasi(f"{ad}: zoom oranı 1'den büyük olmalı")
            m = e.get("merkez", [0.5, 0.5])
            if not (isinstance(m, list) and len(m) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in m)):
                raise EfektHatasi(f"{ad}: zoom merkezi [x, y] 0–1 arasında olmalı")
        elif e["tur"] == "tekrar":
            if not str(e.get("kelime", "")).strip():
                raise EfektHatasi(f"{ad}: tekrar için 'kelime' gerekli")
        elif e["tur"] == "donma":
            if not 0 < float(e.get("sure", DONMA_SN)) <= DONMA_EN_COK:
                raise EfektHatasi(f"{ad}: donma süresi 0–{DONMA_EN_COK} sn olmalı")


def efekt_uyarilari(efektler: list, hedef: str) -> list[str]:
    """Sıklık kuralları (yalnız uyarı): aynı ses art arda; derlemede bir dakikada 2'den fazla ses efekti."""
    out = []
    sesler = sorted((e for e in efektler if e.get("tur") == "ses" and e.get("yalniz") in (None, hedef)),
                    key=lambda e: (e["video"], e["zaman"]))
    for a, b in zip(sesler, sesler[1:]):
        if a.get("ses") and a.get("ses") == b.get("ses"):
            out.append(f"aynı ses art arda: {a['ses']} ({a['zaman']} ve {b['zaman']})")
    if hedef == "derleme":
        for i, a in enumerate(sesler):
            ayni = [b for b in sesler[i:] if b["video"] == a["video"] and b["zaman"] - a["zaman"] < 60]
            if len(ayni) > 2:
                out.append(f"bir dakikada {len(ayni)} ses efekti ({a['video']} {a['zaman']} sn'den)")
                break
    return out


# --- parçalara dağıtma ---------------------------------------------------------------------------------------

def dagit(parcalar: list[dict], efektler: list | None, hedef: str, seans: Path | None = None) -> list[dict]:
    """Efektleri, zamanı içine düşen parçalara `"efekt"` listesi olarak dağıtır (girdiyi değiştirmez). Her öğede
    `t`: parçanın çıktı zamanında başlangıç (ağır çekimde ×2; efekt yine normal hızda). Tekrar efekti transkriptten
    söyleyiş zamanlarına (`anlar`) açılır."""
    efektler = [e for e in (efektler or []) if e.get("yalniz") in (None, hedef)]
    if not efektler and not any(p.get("muzik") for p in parcalar):
        return parcalar
    out = []
    for p in parcalar:
        bas, sure = float(p["bas"]), float(p["sure"])
        kat = 2 if p.get("yavas") else 1
        cikis = round(sure * kat * FPS) / FPS
        liste = []
        if p.get("muzik"):  # {"dosya", "bas"?, "seviye"?} ya da dosya adı
            m = p["muzik"] if isinstance(p["muzik"], dict) else {"dosya": p["muzik"]}
            liste.append({"tur": "ses", "muzik": m["dosya"], "bas": float(m.get("bas", 0.0)), "sure": cikis,
                          **({"seviye": m["seviye"]} if "seviye" in m else {}), "t": 0.0})
        for e in efektler:
            if e["video"] != p["video"] or e["tur"] == "donma":  # donma parçayı böler (donma_bol), katman değil
                continue
            z = float(e["zaman"])
            if e["tur"] == "ses" and e.get("kapat"):
                z -= KAPAT_ONCE
            if e["tur"] == "tekrar":
                anlar = [a for a in tekrar_anlari(seans, e) if bas <= a < bas + sure]
                if len(anlar) < 2:
                    continue
                liste.append({**e, "t": round((anlar[0] - bas) * kat, 3),
                              "anlar": [round((a - bas) * kat, 3) for a in anlar]})
                continue
            if not (bas <= z < bas + sure):
                continue
            liste.append({**e, "t": round(max(z - bas, 0.0) * kat, 3)})
        out.append({**p, "efekt": liste, "_cikis": cikis} if liste else p)
    return out


def donma_bol(parcalar: list[dict], efektler: list | None, hedef: str) -> list[dict]:
    """Donma efektlerinin düştüğü parçaları o anda ikiye böler; ilk yarıya `"donma": {"kelime", "sure"}` yazılır
    (birleştirmede ardına donmuş kare klibi girer). Mim ve geçiş ikinci yarıda kalır. Ağır çekim parça bölünmez.
    Girdiyi değiştirmez."""
    donmalar = sorted((e for e in (efektler or []) if e.get("tur") == "donma" and e.get("yalniz") in (None, hedef)),
                      key=lambda e: float(e["zaman"]))
    if not donmalar:
        return parcalar
    out = []
    for p in parcalar:
        kalan = p
        for e in donmalar:
            bas, sure, z = float(kalan["bas"]), float(kalan["sure"]), float(e["zaman"])
            if e["video"] != kalan["video"] or kalan.get("yavas") or not (bas + 0.1 < z < bas + sure - 0.1):
                continue
            ilk = {k: v for k, v in kalan.items() if k not in ("mim", "gecis")}
            ilk.update(sure=round(z - bas, 3), donma={"kelime": str(e.get("kelime", "")),
                                                     "sure": float(e.get("sure", DONMA_SN))})
            out.append(ilk)
            kalan = {**kalan, "bas": round(z, 3), "sure": round(bas + sure - z, 3)}
        out.append(kalan)
    return out


# --- tekrar ---------------------------------------------------------------------------------------------------

def tekrar_bul(kelimeler: list[Kelime], en_az: int = TEKRAR_EN_AZ, aralik: float = TEKRAR_ARALIK) -> list[dict]:
    """Aynı kelimenin kısa aralıklarla (`aralik` sn) en az `en_az` kez söylendiği diziler:
    [{"kelime", "anlar": [kaynak sn...]}] zaman sırasıyla. Araya başka kelime girebilir."""
    kel = sorted(kelimeler, key=lambda k: k.bas)
    acik: dict[str, list[float]] = {}
    bulunan = []
    for k in kel:
        kk = _kok(k.metin)
        if len(kk) < 2:
            continue
        onceki = acik.get(kk)
        if onceki and k.bas - onceki[-1] <= aralik:
            if k.bas - onceki[-1] > 0.05:
                onceki.append(k.bas)
        else:
            if onceki and len(onceki) >= en_az:
                bulunan.append({"kelime": kk, "anlar": onceki})
            acik[kk] = [k.bas]
    bulunan += [{"kelime": w, "anlar": a} for w, a in acik.items() if len(a) >= en_az]
    return sorted(bulunan, key=lambda d: d["anlar"][0])


def tekrar_anlari(seans: Path | None, e: dict) -> list[float]:
    """Tekrar efektinin söyleyiş zamanları: `anlar` verilmişse o, yoksa transkriptte `zaman`a ±1 sn içinde başlayan
    `kelime` dizisi."""
    if e.get("anlar"):
        return [float(a) for a in e["anlar"]]
    if seans is None:
        return []
    hedef = _kok(e["kelime"])
    for d in tekrar_bul(kayit_kelimeleri(seans, e["video"]), en_az=2):
        if d["kelime"] == hedef and abs(d["anlar"][0] - float(e["zaman"])) <= 1.0:
            return d["anlar"]
    return []


# --- ses ------------------------------------------------------------------------------------------------------


def kapat_araliklari(efektler: list[dict], kelimeler: list[Kelime], bas: float, kat: float = 1) -> list[tuple]:
    """`kapat: true` ses efektlerinin kapattığı kelimelerin kaynak aralıkları (bip atlanır, susturma kalır)."""
    out = []
    for e in efektler:
        if e["tur"] == "ses" and e.get("kapat"):
            z = bas + e["t"] / kat + KAPAT_ONCE
            k = min(kelimeler, key=lambda k: abs(k.bas - z), default=None)
            if k is not None and abs(k.bas - z) <= 0.3:
                out.append((k.bas, k.son))
    return out


# --- yakınlaşma -----------------------------------------------------------------------------------------------


# --- görsel ve tekrar yazısı ----------------------------------------------------------------------------------


# --- komut satırı ---------------------------------------------------------------------------------------------

def _dk(sn: float) -> str:
    return f"{int(sn // 60):02d}:{sn % 60:05.2f}"


if __name__ == "__main__":
    import sys
    from tools.ortak import videolar
    if len(sys.argv) < 3 or sys.argv[1] != "tekrarlar":
        sys.exit("Kullanım: python -m tools.efekt tekrarlar <seans>")
    s = Path(sys.argv[2])
    for v in videolar(Y.kayitlar(s)):
        for d in tekrar_bul(kayit_kelimeleri(s, v.name)):
            print(f"{v.name} | {_dk(d['anlar'][0])} | {d['kelime']} ×{len(d['anlar'])} | zaman={d['anlar'][0]}")
