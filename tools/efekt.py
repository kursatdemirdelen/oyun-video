"""Kurgu efektleri: ses efekti, yakınlaşma, zamanlı görsel ve tekrar yazısı.

`kurgu.json`'daki üst düzey `efektler` listesi kaydın kendi zamanını kullanır (`video`, `zaman` kaynak sn), böylece
aynı efekt derlemede de Short'ta da, sessizlik kısaltması ya da sıra değişse de yerinde kalır. Efekt, zamanı bir
parçanın içine düşen her çıktıda uygulanır (`yalniz`: "derleme" / "shorts" ile sınırlanır).

    {"video": "...mp4", "zaman": 175.2, "tur": "ses", "ses": "hihiha"}            # kanal efektler/katalog.json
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

import json
import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from tools import yollar as Y
from tools.ortak import FF, Kelime

TURLER = ("ses", "zoom", "gorsel", "tekrar", "donma")
KONUMLAR = ("sag_alt", "sol_alt", "sag_ust", "sol_ust", "ust_orta", "alt_orta", "tam")
GIRISLER = ("pop", "kay", "sars", "yay", "yok")
HEDEF_LUFS = -16.0
TEPE = 0.891  # −1 dBFS (alimiter doğrusal sınırı)
KAPAT_ONCE = 0.05  # sn: küfrü kapatan ses kelimeden bu kadar önce başlar
FPS = 60

# Ses türleri: seviye (dB), fon müziği kısma oranı (1 = susar), konuşma kısma oranı, giriş/çıkış yumuşatması (sn).
# Konuşma/oyun sesi varsayılan olarak kısılmaz (kullanıcı: efekt orijinal sesi kesince güzel olmuyor); öğede
# "konusma": 0.5 gibi elle verilebilir.
SES_TURLERI = {
    "mim": {"seviye": 0.0, "fon": 0.75, "konusma": 0.0, "fade": (0.02, 0.05)},
    "kufurlu_mim": {"seviye": 0.0, "fon": 0.75, "konusma": 0.0, "fade": (0.02, 0.01)},
    "kapatma": {"seviye": 0.0, "fon": 0.0, "konusma": 0.0, "fade": (0.01, 0.05)},
    "vurgu": {"seviye": -3.0, "fon": 0.0, "konusma": 0.0, "fade": (0.01, 0.05)},
    "kisa_muzik": {"seviye": -8.0, "fon": 1.0, "konusma": 0.0, "fade": (0.05, 0.3)},
}
PARCA_MUZIK_SEVIYE = -10.0  # dB: parçaya özel müzik, hedef LUFS'e göre (oyun sesinin altında)
KISMA_GECIS = 0.15  # sn: konuşma kısmasının geçişi
FON_GECIS = 0.3  # sn: fon müziğinin kısılma geçişi

ZOOM_GIRIS, ZOOM_CIKIS = 0.12, 0.2  # sn
ZOOM_VARSAYILAN = (0.8, 1.25)  # süre, oran
GORSEL_SN = 2.0
DIKEY_BANT = (0.36, 0.62)  # dikeyde görsel ve tekrar yazısı alanı (yüksekliğe oran): altyazının altı, arayüzün üstü
POP_SN, KAY_SN, SARS_SN, CIKIS_SN = 0.25, 0.3, 0.35, 0.2
YAY_SN, YAY_TEPE = 0.7, 1.28  # yaylı giriş: bu sürede yerine oturur; en çok bu orana taşar (sprite kutusu)

DONMA_SN, DONMA_EN_COK = 0.7, 2.0  # sn: donma süresi (varsayılan, en çok); video bu kadar uzar

TEKRAR_ARALIK = 1.6  # sn: bir tekrar dizisinde iki söyleyiş arası en fazla
TEKRAR_EN_AZ = 3
TEKRAR_KALMA = 0.5  # sn: son söyleyişten sonra yazılar bu kadar kalır
TEKRAR_EN_COK = 6  # ekranda aynı anda en fazla yazı
TEKRAR_RENK = [(255, 255, 255), (255, 255, 255), (255, 220, 60), (255, 150, 40), (255, 80, 60), (255, 60, 60)]


class EfektHatasi(ValueError):
    pass


def _kok(metin: str) -> str:
    from tools.sansur import normalize
    return normalize(re.split(r"['’`]", metin, maxsplit=1)[0])


# --- katalog -------------------------------------------------------------------------------------------------

def efekt_klasoru() -> Path:
    from tools.kanal import kanal
    return kanal().klasor / "efektler"


@lru_cache(maxsize=4)
def _katalog_oku(yol: str, mtime: float) -> dict:
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def katalog() -> dict:
    """Kanalın `efektler/katalog.json`'u ({"hedef_lufs", "sesler": {ad: {...}}}); yoksa boş katalog."""
    yol = efekt_klasoru() / "katalog.json"
    if not yol.exists():
        return {"hedef_lufs": HEDEF_LUFS, "sesler": {}}
    return _katalog_oku(str(yol), yol.stat().st_mtime)


@lru_cache(maxsize=64)
def _lufs(yol: str, mtime: float) -> float:
    from tools.kurgu import ses_lufs
    return ses_lufs(Path(yol))


def ses_bilgisi(e: dict) -> dict:
    """Ses efekti öğesinin çözülmüş hali: dosya, tür, kesim (bas, sure), kazanç (dB), yumuşatma, kısmalar.
    Efekt öğesindeki `bas` / `sure` / `seviye` katalogu ezer."""
    k = katalog()
    if e.get("muzik"):  # parçaya özel müzik (kanal muzik/ klasörü): fon susar, şarkı `bas` sn'den çalar
        from tools.kanal import kanal
        dosya = kanal().muzik / e["muzik"]
        tur, lufs, bas, sure, seviye = "kisa_muzik", None, 0.0, None, PARCA_MUZIK_SEVIYE
    elif e.get("ses"):
        kayit = k["sesler"].get(e["ses"])
        if kayit is None:
            raise EfektHatasi(f"ses katalogda yok: {e['ses']!r} (efektler/katalog.json)")
        dosya = efekt_klasoru() / kayit["dosya"]
        tur = kayit.get("tur", "vurgu")
        lufs = kayit.get("lufs")
        bas, sure = float(kayit.get("bas", 0.0)), kayit.get("sure")
        seviye = kayit.get("seviye")
    elif e.get("dosya"):
        dosya = efekt_klasoru() / e["dosya"]
        tur, lufs, bas, sure, seviye = e.get("ses_tur", "vurgu"), None, 0.0, None, None
    else:
        raise EfektHatasi(f"ses efektinde 'ses' (katalog adı) ya da 'dosya' gerekli: {e}")
    if tur not in SES_TURLERI:
        raise EfektHatasi(f"bilinmeyen ses türü {tur!r}: {e}")
    v = SES_TURLERI[tur]
    if lufs is None:
        lufs = _lufs(str(dosya), dosya.stat().st_mtime)
    bas = float(e.get("bas", bas))
    sure = e.get("sure", sure)
    if sure is None:
        from tools.kurgu import _ses_suresi
        sure = _ses_suresi(dosya) - bas
    seviye = float(e.get("seviye", v["seviye"] if seviye is None else seviye))
    return {"dosya": dosya, "tur": tur, "bas": bas, "sure": float(sure),
            "kazanc": round(float(k.get("hedef_lufs", HEDEF_LUFS)) - float(lufs) + seviye, 2),
            "fade": v["fade"], "fon": float(e.get("fon", v["fon"])), "konusma": float(e.get("konusma", v["konusma"]))}


# --- doğrulama -----------------------------------------------------------------------------------------------

def efektleri_dogrula(efektler: list, seans: Path) -> None:
    """Efekt listesini doğrular; hatada alanı söyleyen EfektHatasi."""
    from tools.kanal import kanal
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
                raise EfektHatasi(f"{ad}: görsel yok: gorseller/mim/{e.get('dosya')}")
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


def _kayit_kelimeleri(seans: Path, video: str) -> list[Kelime]:
    from tools.ortak import json_oku
    a = Y.arac(Path(seans))
    kel: list[Kelime] = []
    for iz in (0, 1):
        p = a / f"{Path(video).stem}.iz{iz}.kelimeler.json"
        if p.exists():
            kel += [Kelime(**d) for d in json_oku(p)]
    return kel


def tekrar_anlari(seans: Path | None, e: dict) -> list[float]:
    """Tekrar efektinin söyleyiş zamanları: `anlar` verilmişse o, yoksa transkriptte `zaman`a ±1 sn içinde başlayan
    `kelime` dizisi."""
    if e.get("anlar"):
        return [float(a) for a in e["anlar"]]
    if seans is None:
        return []
    hedef = _kok(e["kelime"])
    for d in tekrar_bul(_kayit_kelimeleri(seans, e["video"]), en_az=2):
        if d["kelime"] == hedef and abs(d["anlar"][0] - float(e["zaman"])) <= 1.0:
            return d["anlar"]
    return []


# --- ses ------------------------------------------------------------------------------------------------------

def _trap(a: float, b: float, r: float) -> str:
    return f"clip(min((t-{a - r:.3f})/{r},({b + r:.3f}-t)/{r}),0,1)"


def ses_efektleri(efektler: list[dict], cikis: float) -> list[dict]:
    """Parçanın ses efektleri, çıktı zamanında: {"bilgi", "t", "sure"} (parça sonunda kesilmiş)."""
    out = []
    for e in efektler:
        if e["tur"] != "ses":
            continue
        b = ses_bilgisi(e)
        sure = min(b["sure"], cikis - e["t"])
        if sure > 0.02:
            out.append({"bilgi": b, "t": e["t"], "sure": round(sure, 3), "kapat": bool(e.get("kapat"))})
    return out


def ses_filtresi(sesler: list[dict], konusma: str, ilk_giris: int, cikis_etiket: str) -> tuple[list, list[str]]:
    """Konuşma+oyun sesine (`konusma` etiketi) efekt seslerini karıştırır; konuşmalı mim çalarken konuşma kısılır.
    Döner: (ek ffmpeg girdileri, filtre parçaları). i. ses `ilk_giris + i` numaralı girdidir."""
    if not sesler:
        return [], [f"{konusma}anull{cikis_etiket}"]
    girdi, f, etiketler = [], [], []
    kisma = [(s["t"], s["t"] + s["sure"], s["bilgi"]["konusma"]) for s in sesler if s["bilgi"]["konusma"] > 0]
    if kisma:
        from tools.sansur import ifade_max
        terim = [f"{k}*{_trap(a, b, KISMA_GECIS)}" for a, b, k in kisma]
        f.append(f"{konusma}volume='1-{ifade_max(terim)}':eval=frame[ek_k]")
        konusma = "[ek_k]"
    for i, s in enumerate(sesler):
        b = s["bilgi"]
        girdi += ["-i", b["dosya"]]
        fi, fo = b["fade"]
        fo = min(fo, s["sure"] / 2)
        ms = round(s["t"] * 1000)
        f.append(f"[{ilk_giris + i}:a]aresample=48000,aformat=channel_layouts=stereo,"
                 f"atrim=start={b['bas']:.3f}:duration={s['sure']:.3f},asetpts=PTS-STARTPTS,"
                 f"volume={b['kazanc']:.2f}dB,alimiter=limit={TEPE}:level=disabled,"
                 f"afade=t=in:d={fi},afade=t=out:st={s['sure'] - fo:.3f}:d={fo},"
                 f"adelay={ms}|{ms}[ek{i}]")
        etiketler.append(f"[ek{i}]")
    f.append(f"{konusma}{''.join(etiketler)}amix=inputs={len(sesler) + 1}:duration=first:normalize=0{cikis_etiket}")
    return girdi, f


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


def fon_araliklari(parcalar: list[dict]) -> list[tuple[float, float, float]]:
    """Birleşik zaman çizgisinde fon müziğinin efekt yüzünden kısılacağı aralıklar: (a, b, kısma oranı)."""
    from tools.tetik import _yerlesim
    yerlesim, _ = _yerlesim(parcalar)
    out = []
    for p, t0, kat in yerlesim:
        cikis = round(float(p["sure"]) * kat * FPS) / FPS
        for s in ses_efektleri(p.get("efekt") or [], cikis):
            if s["bilgi"]["fon"] > 0:
                out.append((round(t0 + s["t"], 3), round(t0 + s["t"] + s["sure"], 3), s["bilgi"]["fon"]))
    return out


def efekt_wav_uret(parcalar: list[dict], sure: float, kayma: float, hedef: Path) -> Path | None:
    """Tüm ses efektleri tek iz olarak (Resolve), birleşik zaman çizgisinde (`kayma`: giriş klibi). Efekt yoksa None."""
    from tools.kurgu import ARA_SES, _ff
    from tools.tetik import _yerlesim
    yerlesim, _ = _yerlesim(parcalar)
    sesler = []
    for p, t0, kat in yerlesim:
        cikis = round(float(p["sure"]) * kat * FPS) / FPS
        sesler += [{**s, "t": round(s["t"] + t0 + kayma, 3)} for s in ses_efektleri(p.get("efekt") or [], cikis)]
    if not sesler:
        return None
    girdi, f = ses_filtresi(sesler, "[0:a]", 1, "[e]")
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    _ff(["-f", "lavfi", "-t", f"{sure:.3f}", "-i", "anullsrc=r=48000:cl=stereo", *girdi,
         "-filter_complex", ";".join(f), "-map", "[e]", "-t", f"{sure:.3f}", *ARA_SES, hedef])
    return hedef


# --- yakınlaşma -----------------------------------------------------------------------------------------------

def zoom_ifadesi(efektler: list[dict], cikis: float) -> str | None:
    """zoompan `z` ifadesi (in_time'a bağlı); yakınlaşma yoksa None."""
    terim = []
    for e in efektler:
        if e["tur"] != "zoom":
            continue
        a = e["t"]
        b = min(a + float(e.get("sure", ZOOM_VARSAYILAN[0])), cikis)
        oran = float(e.get("oran", ZOOM_VARSAYILAN[1]))
        terim.append(f"{oran - 1:.3f}*clip(min((in_time-{a:.3f})/{ZOOM_GIRIS},({b:.3f}-in_time)/{ZOOM_CIKIS}),0,1)")
    if not terim:
        return None
    from tools.sansur import ifade_max
    return f"1+{ifade_max(terim)}"


def zoom_filtresi(efektler: list[dict], cikis: float, son: str, boyut: tuple[int, int]) -> tuple[str | None, str]:
    """Görüntüye zamanlı yakınlaşma (altyazıdan önce uygulanır). Döner: (filtre ya da None, yeni etiket)."""
    z = zoom_ifadesi(efektler, cikis)
    if z is None:
        return None, son
    W, H = boyut
    x, y = "iw/2", "ih/2"  # merkezli zoom yalnız kendi süresinde hedefe bakar
    for e in efektler:
        if e["tur"] == "zoom" and e.get("merkez"):
            ara = f"between(in_time,{e['t']:.3f},{e['t'] + float(e.get('sure', ZOOM_VARSAYILAN[0])):.3f})"
            mx, my = e["merkez"]
            x, y = f"if({ara},iw*{mx:.3f},{x})", f"if({ara},ih*{my:.3f},{y})"
    return (f"{son}zoompan=z='{z}':x='clip({x}-iw/zoom/2,0,iw-iw/zoom)':y='clip({y}-ih/zoom/2,0,ih-ih/zoom)':d=1:s={W}x{H}:fps={FPS},"
            f"setsar=1[zm]"), "[zm]"


# --- görsel ve tekrar yazısı ----------------------------------------------------------------------------------

def turkce_buyuk(metin: str) -> str:
    return metin.replace("i", "İ").replace("ı", "I").upper()


def _kutu(konum: str, boyut: tuple[int, int], dikey: bool, bant=DIKEY_BANT) -> tuple[int, int]:
    """Görselin en büyük genişlik/yüksekliği (px). Dikeyde köşe görseli bandın %75'ini geçmez."""
    W, H = boyut
    if konum == "tam":
        return (int(W * 0.9), int(H * 0.36)) if dikey else (int(W * 0.78), int(H * 0.8))
    return (int(W * 0.55), int(H * min(0.22, 0.75 * (bant[1] - bant[0])))) if dikey else (int(W * 0.3), int(H * 0.36))


def _merkez(konum: str, w: int, h: int, boyut: tuple[int, int], dikey: bool, bant=DIKEY_BANT) -> tuple[int, int]:
    """Görselin son konumdaki merkezi. Dikeyde üst yazı + altyazı (üstte, ~%35'e kadar) ve Shorts arayüzü (altta)
    boş kalır: görseller `bant` içinde (sığdır düzeninde görüntü bandı)."""
    W, H = boyut
    m = round(W * 0.04)
    if dikey:
        ust, alt = round(H * bant[0]), round(H * bant[1])
        y_orta = (ust + alt) // 2
        if konum == "tam":
            return W // 2, round(H * sum(bant) / 2)
        x = {"sag": W - m - w // 2, "sol": m + w // 2}.get(konum.split("_")[0], W // 2)
        y = {"ust": ust + h // 2, "alt": alt - h // 2}.get(konum.split("_")[1] if "_" in konum else "", y_orta)
        if konum in ("ust_orta",):
            y = ust + h // 2
        if konum in ("alt_orta",):
            y = alt - h // 2
        return x, y
    alt_pay = round(H * 0.2)  # altyazı
    if konum == "tam":
        return W // 2, H // 2
    return {
        "sag_alt": (W - m - w // 2, H - alt_pay - h // 2),
        "sol_alt": (m + w // 2, H - alt_pay - h // 2),
        "sag_ust": (W - m - w // 2, m + h // 2),
        "sol_ust": (m + w // 2, m + h // 2),
        "ust_orta": (W // 2, m + h // 2),
        "alt_orta": (W // 2, H - alt_pay - h // 2),
    }[konum]


def _pop_olcek(t: float) -> float:
    """Pop girişinde ölçek: 0 → 1,12 (0,6·POP_SN) → 1."""
    if t >= POP_SN:
        return 1.0
    a = POP_SN * 0.6
    return 0.3 + (1.12 - 0.3) * t / a if t < a else 1.12 - 0.12 * (t - a) / (POP_SN - a)


def _yay_olcek(t: float) -> float:
    """Yaylı girişte ölçek: sıfırdan büyür, ~%25 taşar, sönümlenerek 1'e oturur (YAY_SN'den sonra tam 1)."""
    if t >= YAY_SN:
        return 1.0
    return 1 - math.exp(-7 * t) * math.cos(16 * t)


def _sprite_uret(img, sure: float, giris: str, hedef: Path) -> tuple[Path, int, int]:
    """Görselin canlandırılmış hali (pop/yay ölçeği + çıkış saydamlığı) şeffaf .mov olarak; kutu boyutu w, h."""
    from PIL import Image
    w, h = img.size
    tepe = YAY_TEPE if giris == "yay" else 1.12
    kw, kh = math.ceil(w * tepe) // 2 * 2 + 2, math.ceil(h * tepe) // 2 * 2 + 2
    kare = Path(hedef).with_suffix("")
    kare.mkdir(parents=True, exist_ok=True)
    n = max(1, round(sure * FPS))
    sabit = None
    for i in range(n):
        t = i / FPS
        s = _pop_olcek(t) if giris == "pop" else _yay_olcek(t) if giris == "yay" else 1.0
        alfa = min(1.0, (sure - t) / CIKIS_SN) if sure - t < CIKIS_SN else 1.0
        if giris not in ("pop", "yay") and t < 0.12:
            alfa = min(alfa, t / 0.12)
        if s == 1.0 and alfa == 1.0 and sabit is not None:
            sabit.save(kare / f"{i:04d}.png")
            continue
        tuval = Image.new("RGBA", (kw, kh), (0, 0, 0, 0))
        g = img.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS) if s != 1.0 else img
        if alfa < 1.0:
            a = g.getchannel("A").point(lambda v: round(v * max(alfa, 0)))
            g = g.copy()
            g.putalpha(a)
        tuval.alpha_composite(g, ((kw - g.width) // 2, (kh - g.height) // 2))
        tuval.save(kare / f"{i:04d}.png")
        if s == 1.0 and alfa == 1.0:
            sabit = tuval
    hedef = Path(hedef)
    subprocess.run([FF, "-v", "error", "-y", "-framerate", str(FPS), "-i", str(kare / "%04d.png"),
                    "-c:v", "qtrle", "-pix_fmt", "argb", str(hedef)], check=True)
    for p in kare.iterdir():
        p.unlink()
    kare.rmdir()
    return hedef, kw, kh


def gorsel_hazirla(dosya: Path, konum: str, boyut: tuple[int, int], dikey: bool, oran: float | None = None,
                   bant=DIKEY_BANT):
    """Mim görselini kutuya sığdırır (RGBA PIL görüntüsü; çerçevesiz)."""
    from PIL import Image, ImageOps
    img = Image.open(dosya).convert("RGBA")
    kw, kh = _kutu(konum, boyut, dikey, bant)
    if oran:
        kw = min(int(boyut[0] * float(oran)), boyut[0])
    return ImageOps.contain(img, (kw, kh), Image.LANCZOS)


def _yazi_gorseli(metin: str, punto: int, renk, aci: float, font: Path):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(str(font), punto)
    kenar = max(4, punto // 14)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    x0, y0, x1, y1 = d.textbbox((0, 0), metin, font=f, stroke_width=kenar)
    img = Image.new("RGBA", (x1 - x0 + 8, y1 - y0 + 8), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((4 - x0, 4 - y0), metin, font=f, fill=renk, stroke_width=kenar, stroke_fill="black")
    return img.rotate(aci, expand=True, resample=Image.BICUBIC)


def _tekrar_yerlesim(n: int, boyut: tuple[int, int], dikey: bool, bant=DIKEY_BANT) -> list[tuple[int, int, int, float]]:
    """Tekrar yazılarının merkezi, puntosu ve açısı: her yeni yazı daha büyük, sağ-sol dönüşümlü, aşağı iner."""
    W, H = boyut
    out = []
    for i in range(n):
        punto = round((W * (0.10 if dikey else 0.05)) * (1 + 0.22 * i))
        dx = round(W * (0.16 if dikey else 0.12)) * (-1 if i % 2 == 0 else 1)
        y = round(H * ((bant[0] + 0.05 + 0.04 * i) if dikey else (0.16 + 0.11 * i)))
        out.append((W // 2 + dx, y, punto, (-7 if i % 2 == 0 else 6)))
    return out


def katman_ogeleri(efektler: list[dict], cikis: float, boyut: tuple[int, int], dikey: bool,
                   gecici: Path, ad: str, bant: tuple[float, float] | None = None) -> list[dict]:
    """Parçanın görsel ve tekrar yazısı katmanları: {"dosya" (.mov), "x", "y" (sol üst, son konum), "a", "b",
    "giris", "karart"} çıktı zamanında. `bant`: dikeyde görsel alanı (yüksekliğe oran; yoksa DIKEY_BANT)."""
    bant = bant or DIKEY_BANT
    from tools.kanal import kanal
    from tools.stil import stil_aktif, stil_fontu
    from tools.ortak import FONT
    out = []
    for j, e in enumerate(efektler):
        if e["tur"] == "gorsel":
            konum = e.get("konum", "ust_orta" if dikey else "sag_alt")
            giris = e.get("giris", "pop")
            a = e["t"]
            b = min(a + float(e.get("sure", GORSEL_SN)), cikis)
            if b - a < 0.2:
                continue
            img = gorsel_hazirla(kanal().mimler / e["dosya"], konum, boyut, dikey, e.get("oran"), bant)
            mov, kw, kh = _sprite_uret(img, b - a, giris, gecici / f"{ad}_g{j}.mov")
            cx, cy = _merkez(konum, img.width, img.height, boyut, dikey, bant)
            out.append({"dosya": mov, "x": cx - kw // 2, "y": cy - kh // 2, "w": kw, "h": kh, "a": a, "b": b,
                        "giris": giris, "karart": konum == "tam", "konum": konum})
        elif e["tur"] == "tekrar":
            anlar = [t for t in e["anlar"] if t < cikis][:TEKRAR_EN_COK]
            if len(anlar) < 2:
                continue
            b = min(anlar[-1] + TEKRAR_KALMA + 0.4, cikis)
            font = stil_fontu("ust") if stil_aktif() else Path(FONT)
            metin = turkce_buyuk(str(e.get("yazi") or e["kelime"]))
            metin = metin if metin.endswith(("!", "?")) else metin + "!"
            for i, ((cx, cy, punto, aci), a) in enumerate(zip(_tekrar_yerlesim(len(anlar), boyut, dikey, bant), anlar)):
                renk = TEKRAR_RENK[min(i, len(TEKRAR_RENK) - 1)]
                img = _yazi_gorseli(metin, punto, renk, aci, font)
                mov, kw, kh = _sprite_uret(img, b - a, "pop", gecici / f"{ad}_t{j}_{i}.mov")
                out.append({"dosya": mov, "x": cx - kw // 2, "y": cy - kh // 2, "w": kw, "h": kh, "a": a, "b": b,
                            "giris": "pop", "karart": False, "konum": "tekrar"})
    return out


def _konum_ifadesi(k: dict, boyut: tuple[int, int]) -> tuple[str, str]:
    """overlay x/y ifadeleri: kay (kenardan), sars (titreme), diğerleri sabit."""
    W, H = boyut
    x, y, a = k["x"], k["y"], k["a"]
    if k["giris"] == "kay":
        bas = (W + 10) if (k["x"] + k["w"] / 2) >= W / 2 else -(k["w"] + 10)
        p = f"clip((t-{a:.3f})/{KAY_SN},0,1)"
        e = f"(1-pow(1-{p},3))"  # ease-out
        return f"{bas}+({x}-({bas}))*{e}", str(y)
    if k["giris"] == "sars":
        g = max(4, round(W * 0.008))
        s = f"if(lt(t-{a:.3f},{SARS_SN}),{g}*sin((t-{a:.3f})*70)*(1-(t-{a:.3f})/{SARS_SN}),0)"
        return f"{x}+{s}", f"{y}+{s}*0.6"
    return str(x), str(y)


def katman_filtresi(katmanlar: list[dict], son: str, ilk_giris: int, boyut: tuple[int, int],
                    cikis: float) -> tuple[list, list[str], str]:
    """Katmanları zaman pencerelerinde yakar (tam ekran görselde arka plan kararır). Döner: (girdiler, filtreler,
    yeni etiket)."""
    girdi, f = [], []
    for i, k in enumerate(katmanlar):
        a, b = k["a"], k["b"]
        if k["karart"]:
            f.append(f"{son}drawbox=x=0:y=0:w=iw:h=ih:color=black@0.55:t=fill:"
                     f"enable='between(t,{a:.3f},{b - CIKIS_SN:.3f})'[kk{i}]")
            son = f"[kk{i}]"
        girdi += ["-i", k["dosya"]]
        x, y = _konum_ifadesi(k, boyut)
        f.append(f"[{ilk_giris + i}:v]setpts=PTS+{a:.3f}/TB[ks{i}];"
                 f"{son}[ks{i}]overlay=x='{x}':y='{y}':eval=frame:eof_action=pass:"
                 f"enable='between(t,{a:.3f},{b:.3f})'[ko{i}]")
        son = f"[ko{i}]"
    return girdi, f, son


def resolve_gorselleri(parcalar: list[dict], boyut: tuple[int, int], kayma: float, klasor: Path) -> list[dict]:
    """Görsel ve tekrar efektlerinin Resolve için sabit tam kare PNG'leri (canlandırma Resolve'a girmez):
    {"dosya", "zaman", "sure", "iz": 3}."""
    from PIL import Image
    from tools.tetik import _yerlesim
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    yerlesim, _ = _yerlesim(parcalar)
    out = []
    for n, (p, t0, kat) in enumerate(yerlesim):
        if not p.get("efekt"):
            continue
        cikis = round(float(p["sure"]) * kat * FPS) / FPS
        for i, k in enumerate(katman_ogeleri(p["efekt"], cikis, boyut, False, klasor, f"r{n:03d}")):
            tuval = Image.new("RGBA", boyut, (0, 0, 0, 140 if k["karart"] else 0))
            kare = klasor / f"r{n:03d}_{i}.png"
            subprocess.run([FF, "-v", "error", "-y", "-sseof", "-0.25", "-i", str(k["dosya"]), "-frames:v", "1",
                            str(kare)], check=True)
            g = Image.open(kare).convert("RGBA")
            tuval.alpha_composite(g, (max(k["x"], 0), max(k["y"], 0)))
            tuval.save(kare)
            Path(k["dosya"]).unlink()
            out.append({"dosya": kare, "zaman": round(t0 + k["a"] + kayma, 3), "sure": round(k["b"] - k["a"], 3),
                        "iz": 3})
    return out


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
        for d in tekrar_bul(_kayit_kelimeleri(s, v.name)):
            print(f"{v.name} | {_dk(d['anlar'][0])} | {d['kelime']} ×{len(d['anlar'])} | zaman={d['anlar'][0]}")
