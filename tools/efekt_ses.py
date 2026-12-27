"""Efekt sesleri: katalog, seviye, konuşmaya karıştırma, fon müziğini kısma, Resolve için tek iz."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from tools.cizelge import cizelge_yerlesimi
from tools.kanal import kanal
from tools.klip import ARA_SES, ff_calistir
from tools.sansur import ifade_max
from tools.ses import ses_lufs, ses_suresi

HEDEF_LUFS = -16.0
TEPE = 0.891  # −1 dBFS (alimiter doğrusal sınırı)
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


class EfektHatasi(ValueError):
    pass


def efekt_klasoru() -> Path:
    return kanal().sesler


@lru_cache(maxsize=4)
def _katalog_oku(yol: str, mtime: float) -> dict:
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def katalog() -> dict:
    """Kanalın `malzeme/ses/katalog.json`'u ({"hedef_lufs", "sesler": {ad: {...}}}); yoksa boş katalog."""
    yol = efekt_klasoru() / "katalog.json"
    if not yol.exists():
        return {"hedef_lufs": HEDEF_LUFS, "sesler": {}}
    return _katalog_oku(str(yol), yol.stat().st_mtime)


@lru_cache(maxsize=64)
def _lufs(yol: str, mtime: float) -> float:
    return ses_lufs(Path(yol))


def ses_bilgisi(e: dict) -> dict:
    """Ses efekti öğesinin çözülmüş hali: dosya, tür, kesim (bas, sure), kazanç (dB), yumuşatma, kısmalar.
    Efekt öğesindeki `bas` / `sure` / `seviye` katalogu ezer."""
    k = katalog()
    if e.get("muzik"):  # parçaya özel müzik (kanal malzeme/muzik/ klasörü): fon susar, şarkı `bas` sn'den çalar
        dosya = kanal().muzik / e["muzik"]
        tur, lufs, bas, sure, seviye = "kisa_muzik", None, 0.0, None, PARCA_MUZIK_SEVIYE
    elif e.get("ses"):
        kayit = k["sesler"].get(e["ses"])
        if kayit is None:
            raise EfektHatasi(f"ses katalogda yok: {e['ses']!r} (malzeme/ses/katalog.json)")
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
        sure = ses_suresi(dosya) - bas
    seviye = float(e.get("seviye", v["seviye"] if seviye is None else seviye))
    return {"dosya": dosya, "tur": tur, "bas": bas, "sure": float(sure),
            "kazanc": round(float(k.get("hedef_lufs", HEDEF_LUFS)) - float(lufs) + seviye, 2),
            "fade": v["fade"], "fon": float(e.get("fon", v["fon"])), "konusma": float(e.get("konusma", v["konusma"]))}


def trap(a: float, b: float, r: float) -> str:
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
        terim = [f"{k}*{trap(a, b, KISMA_GECIS)}" for a, b, k in kisma]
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


def fon_araliklari(parcalar: list[dict]) -> list[tuple[float, float, float]]:
    """Birleşik zaman çizgisinde fon müziğinin efekt yüzünden kısılacağı aralıklar: (a, b, kısma oranı)."""
    yerlesim, _ = cizelge_yerlesimi(parcalar)
    out = []
    for p, t0, kat in yerlesim:
        cikis = round(float(p["sure"]) * kat * FPS) / FPS
        for s in ses_efektleri(p.get("efekt") or [], cikis):
            if s["bilgi"]["fon"] > 0:
                out.append((round(t0 + s["t"], 3), round(t0 + s["t"] + s["sure"], 3), s["bilgi"]["fon"]))
    return out


def efekt_wav_uret(parcalar: list[dict], sure: float, kayma: float, hedef: Path) -> Path | None:
    """Tüm ses efektleri tek iz olarak (Resolve), birleşik zaman çizgisinde (`kayma`: giriş klibi). Efekt yoksa None."""
    yerlesim, _ = cizelge_yerlesimi(parcalar)
    sesler = []
    for p, t0, kat in yerlesim:
        cikis = round(float(p["sure"]) * kat * FPS) / FPS
        sesler += [{**s, "t": round(s["t"] + t0 + kayma, 3)} for s in ses_efektleri(p.get("efekt") or [], cikis)]
    if not sesler:
        return None
    girdi, f = ses_filtresi(sesler, "[0:a]", 1, "[e]")
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    ff_calistir(["-f", "lavfi", "-t", f"{sure:.3f}", "-i", "anullsrc=r=48000:cl=stereo", *girdi,
         "-filter_complex", ";".join(f), "-map", "[e]", "-t", f"{sure:.3f}", *ARA_SES, hedef])
    return hedef
