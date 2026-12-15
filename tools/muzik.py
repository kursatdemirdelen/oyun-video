"""Fon müziği: döngü, konuşmada kısma, seviye."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.cizelge import ek_suresi, parca_mim_suresi
from tools.efekt_ses import FON_GECIS, fon_araliklari
from tools.kanal import kanal
from tools.kelimeler import goreli, kelimeleri_oku
from tools.klip import ARA_SES, ff_calistir
from tools.ortak import FF, incele, mikrofon_var
from tools.sansur import ifade_max
from tools.ses import ort_ses_db, ses_suresi

MUZIK_ALTI_DB = -9.0       # müzik ortalama sesi, oyun+konuşma ortalamasının bu kadar altında
MUZIK_GIRIS_SN, MUZIK_CIKIS_SN = 1.5, 2.5
MUZIK_KISMA, MUZIK_GECIS_SN = 0.6, 0.35  # konuşmada müzik seviyesi ×(1−0.6); yumuşak geçiş süresi


def _konusma_zamani(seans: Path, parcalar: list[dict]) -> list[tuple[float, float]]:
    """Birleşik videonun zaman çizgisinde konuşulan aralıklar (müziği kısmak için), yakınlar birleşik."""
    t0, aralik = 0.0, []
    for p in parcalar:
        kaynak = Y.kayitlar(Path(seans)) / p["video"]
        kel = kelimeleri_oku(seans, kaynak.stem, 0) + (kelimeleri_oku(seans, kaynak.stem, 1)
                                                   if mikrofon_var(incele(kaynak)) else [])
        aralik += [(t0 + a, t0 + b) for a, b in goreli(kel, float(p["bas"]), float(p["sure"]))]
        t0 += round(float(p["sure"]) * (2 if p.get("yavas") else 1) * 60) / 60
        t0 += ek_suresi(p)
    birlesik: list[list[float]] = []
    for a, b in sorted(aralik):
        if birlesik and a - birlesik[-1][1] < 0.6:
            birlesik[-1][1] = max(birlesik[-1][1], b)
        else:
            birlesik.append([a, b])
    return [(a, b) for a, b in birlesik]


def _kisma_ifadesi(konusma: list[tuple[float, float]], kisma: float = MUZIK_KISMA,
                   ek: list[tuple[float, float, float]] = ()) -> str:
    """Konuşma aralıklarında müziği yumuşakça `kisma` oranında kısan volume ifadesi (t'ye bağlı); 1.0 susturur.
    `ek`: (a, b, oran) — ses efekti çalarken fon müziğinin kısılması (tools.efekt.fon_araliklari)."""
    r = MUZIK_GECIS_SN
    if not konusma and not ek:
        return "1"
    trap = [f"clip(min((t-{a - r:.3f})/{r},({b + r:.3f}-t)/{r}),0,1)" for a, b in konusma]
    if not ek:
        return f"1-{kisma}*{ifade_max(trap)}"
    g = FON_GECIS
    terim = [f"{kisma}*{x}" for x in trap] + [f"{o}*clip(min((t-{a - g:.3f})/{g},({b + g:.3f}-t)/{g}),0,1)"
                                              for a, b, o in ek]
    return f"1-{ifade_max(terim)}"


def _susma_araliklari(parcalar: list[dict]) -> list[tuple[float, float]]:
    """Birleşik zaman çizgisinde `"bolum"` alanlı (konuşma bölümü) parçaların ve mimlerin tam aralıkları
    (mim kendi sesiyle duyulur, altında fon müziği çalmaz)."""
    t0, out = 0.0, []

    def ekle(a: float, b: float):
        if out and abs(out[-1][1] - round(a, 3)) < 1e-6:  # bitişik aralıklar tek aralık
            out[-1] = (out[-1][0], round(b, 3))
        else:
            out.append((round(a, 3), round(b, 3)))

    for p in parcalar:
        sure = round(float(p["sure"]) * (2 if p.get("yavas") else 1) * 60) / 60
        if p.get("bolum") is not None:
            ekle(t0, t0 + sure)
        t0 += sure
        mim = parca_mim_suresi(p)
        t0 += ek_suresi(p) - mim  # donmuş kare mimden önce gelir
        if mim:
            ekle(t0, t0 + mim)
        t0 += mim
    return out


def muzik_araliklari(muzik: dict, seans: Path, parcalar: list[dict]) -> tuple[list[tuple[float, float]], float]:
    """Müziğin kısılacağı aralıklar ve kısma oranı. `muzik.konusmada == "sus"` ve bölüm parçaları varsa müzik
    bölümlerin tamamında susar (yalnız nefes ve giriş/bitişte duyulur); yoksa konuşulan yerlerde kısılır."""
    if muzik.get("konusmada") == "sus" and any(p.get("bolum") is not None for p in parcalar):
        return _susma_araliklari(parcalar), 1.0
    return _konusma_zamani(seans, parcalar), MUZIK_KISMA


def _dolu_baslangic(dosya: Path) -> float:
    """Şarkının yarım saniyelik ses seviyesi, şarkı ortancasının yarısına ilk ulaştığı an."""
    raw = subprocess.run([FF, "-v", "error", "-i", str(dosya), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float64)
    pen = 4000  # 0.5 sn
    rms = np.sqrt(np.mean(x[:len(x) // pen * pen].reshape(-1, pen) ** 2, axis=1))
    if not len(rms) or rms.max() == 0:
        return 0.0
    return int(np.argmax(rms >= 0.5 * np.median(rms))) * 0.5


def muzik_dongu(dosya: Path, sure: float, hedef: Path) -> Path:
    """Müziği `sure` uzunluğunda 48 kHz stereo WAV'a çevirir; kısaysa çapraz geçişle döngüler."""
    m = ses_suresi(dosya)
    stereo = "aresample=48000,aformat=channel_layouts=stereo"
    hedef = Path(hedef)
    if m >= sure:
        ff_calistir(["-i", dosya, "-af", stereo, "-t", f"{sure:.4f}", *ARA_SES, hedef])
        return hedef
    tur = max(m - 1.0, m / 2)
    gecis = min(2.0, tur / 2)
    giris = _dolu_baslangic(dosya)  # 2. turdan itibaren şarkının sessiz/yavaş girişi atlanır
    if tur - giris - gecis <= 0:
        giris = 0.0
    n = 1 + max(math.ceil((sure - tur) / (tur - giris - gecis)), 0)
    f = [f"[0:a]{stereo},atrim=duration={tur:.6f},asetpts=PTS-STARTPTS,asplit=2[ilk][govde]",
         f"[govde]atrim=start={giris:.6f},asetpts=PTS-STARTPTS"
         + (f",asplit={n - 1}" + "".join(f"[t{i}]" for i in range(1, n)) if n > 2 else "[t1]")]
    son = "[ilk]"
    for i in range(1, n):
        f.append(f"{son}[t{i}]acrossfade=d={gecis:.6f}:c1=tri:c2=tri[x{i}]")
        son = f"[x{i}]"
    ff_calistir(["-i", dosya, "-filter_complex", ";".join(f), "-map", son, "-t", f"{sure:.4f}", *ARA_SES, hedef])
    return hedef


def _muzik_zinciri(giris: str, sure: float, kazanc_db: float, konusma: list[tuple[float, float]], cikis: str,
                   kisma: float = MUZIK_KISMA, ek: list[tuple[float, float, float]] = ()) -> str:
    return (f"{giris}volume={kazanc_db:.2f}dB,afade=t=in:st=0:d={MUZIK_GIRIS_SN},"
            f"afade=t=out:st={max(sure - MUZIK_CIKIS_SN, 0):.3f}:d={MUZIK_CIKIS_SN},"
            f"volume='{_kisma_ifadesi(konusma, kisma, ek)}':eval=frame{cikis}")


def muzik_wav_uret(muzik: dict, konusma: list[tuple[float, float]], sure: float, ref_db: float,
                   hedef: Path, kisma: float = MUZIK_KISMA, ek: list[tuple[float, float, float]] = ()) -> Path:
    """Yalnız müzik izi (Resolve A2, önizleme karışımı): döngülü, `ref_db`'nin `alti_db` altında, giriş/çıkış
    fade'li, konuşma aralıklarında kısık; uzunluğu `sure`."""
    dosya = kanal().muzik / muzik["dosya"]
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    dongu = muzik_dongu(dosya, sure, hedef.with_name(hedef.stem + ".dongu.wav"))
    kazanc = min(max(ref_db + muzik.get("alti_db", MUZIK_ALTI_DB) - ort_ses_db(dosya), -40), 6)
    betik = hedef.with_name(hedef.stem + ".filtre.txt")  # uzun sohbette ifade Windows komut satırı sınırını aşar
    betik.write_text(_muzik_zinciri("[0:a]", sure, kazanc, konusma, "[m]", kisma, ek), encoding="utf-8")
    ff_calistir(["-i", dongu, "-/filter_complex", betik, "-map", "[m]", "-t", f"{sure:.4f}", *ARA_SES, hedef])
    dongu.unlink()
    betik.unlink()
    return hedef


def muzik_izi(muzik: dict, seans: Path, parcalar: list[dict], ses: Path, sure: float, gsn: float, bsn: float,
               gecici: Path) -> Path:
    """Birleşik sese (`ses`, girişi `gsn`, bitişi `bsn` sn) göre ayarlanmış fon müziği izi."""
    aralik, kisma = muzik_araliklari(muzik, seans, parcalar)
    konusma = [(a + gsn, b + gsn) for a, b in aralik]
    fon = [(a + gsn, b + gsn, o) for a, b, o in fon_araliklari(parcalar)]
    return muzik_wav_uret(muzik, konusma, sure, ort_ses_db(ses, gsn, sure - gsn - bsn),  # kayıt kısmı
                          gecici / "muzik.wav", kisma, fon)
