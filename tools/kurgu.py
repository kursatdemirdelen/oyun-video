"""Kurgu planından (seans/kurgu.json) 4K derleme ve takipli dikey Shorts (1440x2560) üretir.

Kullanım: python -m tools.kurgu <seans> [--sansursuz] [--sadece derleme|shorts]
Çıktı: 3 - Yükle/Uzun video/<baslik>.mp4, 3 - Yükle/Shorts/<ad>/<ad>.mp4 (sansürsüzde _sansursuz eki);
taslak Shorts ve önizleme 2 - Seçim/ altında (düzen: tools/yollar.py)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.altyazi import ass_yaz
from tools.stil import stil_aktif, stil_fontu, ust_yazi_png, ust_yazi_satir_sayisi
from tools.dongu import dongu_uygula
from tools.kirpma import fragman_sec, olu_kirp
from tools.marka_video import bitis_uret, giris_uret
from tools.katman import KUNYE_DIKEY_UST, yazi_png
from tools.dikey import (BANTLI, DUZENLER, SIGDIR_MERKEZ_ORAN, bant_yuksekligi, dikey_filtre, dikey_ham_uret,
                         sigdir_alt_bosluk)
from tools.ilerleme import PARCA_PAYI, parca_sure, pencereler, sirala
from tools.kanal import TAKIP_SINIFLARI, kanal, seans_oyunu
from tools.ortak import (FF, FONT, Kelime, incele, kodlayici,
                         json_oku, mikrofon_var)
from tools.sansur import bip_filtresi, ifade_max, sansurlenecek, sozluk_oku
from tools.tespit import model_yukle, takip_et
from tools.tetik import katmanlar_kur
from tools import efekt as ef

GORSEL_UZANTI = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
MIM_GORSEL_SN = 1.5
YAVAS_MAX = 2
BASLIK_SN = 2.8
MUZIK_ALTI_DB = -9.0       # müzik ortalama sesi, oyun+konuşma ortalamasının bu kadar altında
MUZIK_GIRIS_SN, MUZIK_CIKIS_SN = 1.5, 2.5
MUZIK_KISMA, MUZIK_GECIS_SN = 0.6, 0.35  # konuşmada müzik seviyesi ×(1−0.6); yumuşak geçiş süresi
KUNYE_ARALIK = (3.2, 9.2)  # müzik künyesi: ilk parçada başlıktan sonra görünür (saniye)
KARARMA_DERLEME = (0.5, 0.8)  # derlemede açılış kararmadan gelir, kapanış kararır (saniye)
MIK_SEVIYE = 1.585  # +4 dB, sabit (kelime kelime aç/kıs uzun parçada ffmpeg ifade sınırını aşıyordu)
GENIS, DIKEY, ONIZLEME = (2560, 1440), (1080, 1920), (1280, 720)  # kurgu (iç) çözünürlükleri
# Teslim: son kodlamada büyütülür + hafif keskinleştirilir (YouTube yüksek çözünürlüğe daha iyi kodlayıcı veriyor)
GENIS_TESLIM, DIKEY_TESLIM = (3840, 2160), (1440, 2560)
TESLIM_KESKIN = "unsharp=5:5:0.4:5:5:0,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"  # BT.709 etiketi
TASLAK_BOYUT = (540, 960)  # Short taslağı: hızlı kontrol, cikti/taslak/
UST_YAZI_PUNTO, UST_YAZI_MAKS_SATIR, UST_YAZI_GENISLIK = 104, 3, 0.86  # 1080 genişlikte; satır genişliği oranı
UST_YAZI_Y, GORUNUR_UST = 180, 150  # kes/takip: yazının üst kenarı; Shorts ızgarasında görünen bandın başı
SHORT_EN_KISA, SHORT_EN_UZUN, OLU_BOLGE = 5.0, 60.0, (30.0, 45.0)  # sn; ölü bölge: claude-youtube derlemesi
UST_BAS_SN, UST_SON_SN, UST_GECIS = 3.0, 2.0, 0.3  # üst yazı başta/sonda görünür (döngüde başa bağlanır)
# Ara parçalar: .mov + PCM ses (örnek düzeyinde tam süre). AAC birleştirmede tek sefer kodlanır;
# parça başına AAC çerçeve yuvarlaması concat'te videoda boşluk açıyordu.
ARA_SES = ["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"]
# Dikey ara parçalar kayıpsız: Shorts'ta video yalnız son geçişte bir kez kayıplı kodlanır
ARA_VIDEO = ["-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "-pix_fmt", "yuv420p", "-r", "60"]
GECISLER = ("kes", "bulanik")  # parçadan sonraki kesim: sert ya da bulanık
BULANIK_SN = 0.18  # bulanık geçişte kesimin her iki yanında bulanıklaşan süre (toplam ~0,35 sn; video kısalmaz)
BULANIK_SIGMA = 40  # yatay bulanıklık (dikey çok hafif): hareketli kamera hissi
MARKA_VARSAYILAN = True  # derlemeye kanal girişi/bitişi; planda "giris"/"bitis": false kapatır


def _video_kodla(dikey: bool) -> list[str]:
    k = kodlayici("dikey" if dikey else "genis")
    return k[:k.index("-c:a")]


def _ses_kodla(dikey: bool = False) -> list[str]:
    k = kodlayici("dikey" if dikey else "genis")
    return k[k.index("-c:a"):]


def _ff(args: list, cwd: Path | None = None) -> None:
    r = subprocess.run([FF, "-v", "error", "-y", *map(str, args)], cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"ffmpeg hata verdi:\n{r.stderr[-3000:]}")


def baslik_sar(metin: str, boy: int, genislik: float) -> str:
    """Başlığı FONT'la `boy` puntoda `genislik` pikseli aşmayacak satırlara böler (kelime sınırından)."""
    from PIL import ImageFont
    f = ImageFont.truetype(FONT, boy)
    satirlar: list[str] = []
    for k in metin.split():
        if satirlar and f.getlength(f"{satirlar[-1]} {k}") <= genislik:
            satirlar[-1] += f" {k}"
        else:
            satirlar.append(k)
    return "\n".join(satirlar)


def _dosya_adi(s: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip(" .") or "video"


def _bolumler(plan: dict):
    yield "derleme", plan.get("derleme", [])
    for s in plan.get("shorts", []):
        yield f"short {s['ad']}", s["parcalar"]


def plan_dogrula(plan: dict, seans: Path) -> None:
    seans = Path(seans)
    for ad, parcalar in _bolumler(plan):
        if sum(1 for p in parcalar if p.get("yavas")) > YAVAS_MAX:
            raise ValueError(f"Ağır çekim sınırı: en fazla {YAVAS_MAX} ({ad})")
        for p in parcalar:
            if p["sure"] <= 0:
                raise ValueError(f"Parça süresi pozitif olmalı: {p}")
            video = Y.kayitlar(seans) / p["video"]
            if not video.exists():
                raise FileNotFoundError(f"Video yok: {video}")
            if p.get("gecis", "kes") not in GECISLER:
                raise ValueError(f"Parça gecis {p.get('gecis')!r} geçersiz ({', '.join(GECISLER)}): {p}")
            if p.get("mim") and not (kanal().mimler / p["mim"]).exists():
                raise FileNotFoundError(f"Mim yok: {kanal().mimler / p['mim']}")
            if p.get("mim_kesit") is not None:
                _mim_kesit_dogrula(p)
            if p.get("muzik"):
                m = p["muzik"]["dosya"] if isinstance(p["muzik"], dict) else p["muzik"]
                if not (kanal().muzik / m).exists():
                    raise FileNotFoundError(f"Parça müziği yok: {kanal().muzik / m}")
    for muzik in [plan.get("muzik"), *(s.get("muzik") for s in plan.get("shorts", []))]:
        if muzik and not (kanal().muzik / muzik["dosya"]).exists():
            raise FileNotFoundError(f"Müzik yok: {kanal().muzik / muzik['dosya']}")
    adlar = [s["ad"] for s in plan.get("shorts", [])]
    if tekrar := sorted({a for a in adlar if adlar.count(a) > 1}):
        raise ValueError(f"Short adı tekrar ediyor: {', '.join(tekrar)} (her Short'un ad'ı benzersiz olmalı)")
    for s in plan.get("shorts", []):
        if s.get("ust_yazi") and ust_yazi_satir_sayisi(s["ust_yazi"], UST_YAZI_PUNTO,
                                                       DIKEY[0] * UST_YAZI_GENISLIK) > UST_YAZI_MAKS_SATIR:
            raise ValueError(f"ust_yazi {UST_YAZI_MAKS_SATIR} satıra sığmıyor (short {s['ad']}); kısalt")
        if s.get("duzen", "kes") not in DUZENLER:
            raise ValueError(f"Geçersiz duzen: {s['duzen']!r} (short {s['ad']}; geçerli: {', '.join(DUZENLER)})")
    if plan.get("efektler"):
        ef.efektleri_dogrula(plan["efektler"], seans)
    sureler: dict[str, float] = {}  # videolar en sonda açılır: ucuz denetimler önce
    for _, parcalar in _bolumler(plan):
        for p in parcalar:
            if p["video"] not in sureler:
                sureler[p["video"]] = incele(Y.kayitlar(seans) / p["video"]).sure
            if p["bas"] + p["sure"] > sureler[p["video"]] + 0.1:
                raise ValueError(f"Parça kaydın sonunu aşıyor ({sureler[p['video']]:.2f} sn): {p}")


def short_suresi(short: dict) -> float:
    """Short'un çıkış süresi: parçalar (ağır çekim ×2) + varsa mimler."""
    sure = sum(float(p["sure"]) * (2 if p.get("yavas") else 1) for p in short["parcalar"])
    for p in short["parcalar"]:
        if p.get("mim") and (kanal().mimler / p["mim"]).exists():
            sure += parca_mim_suresi(p)
    return sure  # donma efektleri sayılmaz (planın efekt listesinde; uyarı için önemsiz)


def plan_uyarilari(plan: dict, seans: Path) -> list[str]:
    """Üretimi durdurmayan uyarılar: Short süresi (30–45 sn ölü bölge, 60 sn üstü, 5 sn altı)."""
    uyarilar = []
    for s in plan.get("shorts", []):
        sure = short_suresi(s)
        if sure < SHORT_EN_KISA:
            uyarilar.append(f"Short {s['ad']}: {sure:.1f} sn, {SHORT_EN_KISA:.0f} sn'den kısa; izleyici ne olduğunu anlamadan biter")
        elif sure > SHORT_EN_UZUN:
            uyarilar.append(f"Short {s['ad']}: {sure:.1f} sn, {SHORT_EN_UZUN:.0f} sn'yi aşıyor; tamamlanma oranı düşer")
        elif OLU_BOLGE[0] < sure <= OLU_BOLGE[1]:
            uyarilar.append(f"Short {s['ad']}: {sure:.1f} sn, {OLU_BOLGE[0]:.0f}–{OLU_BOLGE[1]:.0f} sn ölü bölge; "
                            f"{OLU_BOLGE[0]:.0f} sn altına kısalt ya da {OLU_BOLGE[1]:.0f} sn üstüne uzat")
    for hedef in ("derleme", "shorts"):
        uyarilar += [f"efekt ({hedef}): {u}" for u in ef.efekt_uyarilari(plan.get("efektler") or [], hedef)]
    return uyarilar


def _duzelt(kelimeler: list[Kelime], duzeltmeler: list[dict]) -> list[Kelime]:
    """Aralıktaki (bas..son, kelimenin orta noktası) yanlış kelimeleri verilen metinle değiştirir;
    yeni kelimeler, silinenlerin kapladığı süreye eşit paylaştırılır."""
    for d in duzeltmeler:
        ic = [k for k in kelimeler if d["bas"] <= (k.bas + k.son) / 2 <= d["son"]]
        if not ic:
            continue
        yeni, t0, t1 = d["metin"].split(), ic[0].bas, ic[-1].son
        adim = (t1 - t0) / max(len(yeni), 1)
        degisen = [Kelime(m, round(t0 + i * adim, 3), round(t0 + (i + 1) * adim, 3), ic[0].iz)
                   for i, m in enumerate(yeni)]
        kelimeler = [k for k in kelimeler if k not in ic] + degisen
        kelimeler.sort(key=lambda k: k.bas)
    return kelimeler


def _temizle(kelimeler: list[Kelime]) -> list[Kelime]:
    """Whisper artıkları: sıfır süreli kelimeler (uydurma tekrarlar) atılır; ayrı gelen ek ("GLi", "'lerle")
    önceki kelimeye bağlanır."""
    sonuc: list[Kelime] = []
    for k in kelimeler:
        if k.son - k.bas < 0.01:
            continue
        if sonuc and k.metin[:1] in ("'", "’"):
            o = sonuc.pop()
            k = Kelime(o.metin + k.metin, o.bas, k.son, o.iz)
        sonuc.append(k)
    return sonuc


def _kelimeler(seans: Path, stem: str, iz: int) -> list[Kelime]:
    p = Y.arac(seans) / f"{stem}.iz{iz}.kelimeler.json"
    kel = [Kelime(**d) for d in json_oku(p)] if p.exists() else []
    duz = Y.arac(seans) / "duzeltme.json"  # elle altyazı düzeltmeleri: [{"iz", "bas", "son", "metin", "video"?}]
    if kel and duz.exists():
        kel = _duzelt(kel, [d for d in json_oku(duz) if d["iz"] == iz and d.get("video", stem) == stem])
    return _temizle(kel)


def _goreli(kelimeler: list[Kelime], bas: float, sure: float) -> list[tuple[float, float]]:
    return [(round(max(k.bas - bas, 0), 3), round(min(k.son - bas, sure), 3))
            for k in kelimeler if k.son > bas and k.bas < bas + sure]


MIK_TEMIZLE = "highpass=f=80"  # yalnız uğultu; afftdn (nf=-25) 1 kHz üstünü ~12 dB kısıp sesi boğuyordu


def _ses_filtresi(ai: int, kel: dict[int, list[Kelime]], bas: float, sure: float, mik: bool,
                  sozluk: list[str] | None, kapat: list[tuple[float, float]] = ()) -> tuple[list[str], str]:
    """Sistem+Discord (iz0) ve mikrofon (iz1) karışımı: mikrofon konuşurken öne çıkar, küfürler bip'lenir.
    Zamanlar girdinin başına (kaynakta `bas`) göredir. Döner: (filtre parçaları, çıkış etiketi)."""
    stereo = "aresample=48000,aformat=channel_layouts=stereo"
    bip = {iz: ([] if sozluk is None else _goreli(sansurlenecek(kel[iz], sozluk), bas, sure)) for iz in (0, 1)}
    kap = [(a - bas, b - bas) for a, b in kapat]  # ses efektinin kapattığı küfür: susar, bip çalmaz

    def bipsiz(liste):
        return [x for x in liste if any(x[0] < kb and x[1] > ka for ka, kb in kap)]
    f = [f"[{ai}:a:0]{stereo}[a0r]", bip_filtresi(bip[0], "[a0r]", "[a0]", bipsiz(bip[0]))]
    if not mik:
        return f, "[a0]"
    f += [f"[{ai}:a:1]{stereo},{MIK_TEMIZLE},volume={MIK_SEVIYE}[a1r]", bip_filtresi(bip[1], "[a1r]", "[a1]", bipsiz(bip[1])),
          "[a0][a1]amix=inputs=2:duration=first:normalize=0[am]"]
    return f, "[am]"


def ses_parca_uret(parca: dict, seans: Path, hedef: Path, sozluk: list[str] | None,
                   tutamac: float = 2.0) -> dict:
    """Parçanın bip'li konuşma + oyun sesini, iki yanda `tutamac` sn payla 48 kHz stereo WAV yazar (Resolve A1).
    Pay kaydın başı/sonunda kısalır. Döner: {"ses", "ses_bas" (WAV'da parçanın başladığı sn), "ses_sure"}."""
    if parca.get("yavas"):
        raise ValueError(f"Ağır çekimli parçanın ayrı sesi üretilmez: {parca}")
    seans = Path(seans)
    kaynak = Y.kayitlar(seans) / parca["video"]
    bilgi = incele(kaynak)
    bas, sure = float(parca["bas"]), float(parca["sure"])
    a0 = max(bas - tutamac, 0.0)
    uzunluk = round((min(bas + sure + tutamac, bilgi.sure) - a0) * 48000) / 48000
    kel = {iz: _kelimeler(seans, kaynak.stem, iz) for iz in (0, 1)}
    kapat = ef.kapat_araliklari(parca.get("efekt") or [], kel[0] + kel[1], bas)
    f, ses = _ses_filtresi(0, kel, a0, uzunluk, mikrofon_var(bilgi), sozluk, kapat)
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    _ff(["-ss", f"{a0:.4f}", "-t", f"{uzunluk:.4f}", "-i", kaynak, "-filter_complex", ";".join(f) + f";{ses}aresample=async=1:first_pts=0,apad[ao]",  # AAC ön dolgusu: baş sessizlikle
         "-map", "[ao]", "-t", f"{uzunluk:.4f}", *ARA_SES, hedef.resolve()])
    return {"ses": hedef, "ses_bas": round(bas - a0, 4), "ses_sure": uzunluk}


def parca_uret(parca: dict, seans: Path, hedef: Path, dikey: bool, sozluk: list[str] | None,
               baslik: str | None, model, gecici: Path, giris_kararma: float = 0.0,
               cikis_kararma: float = 0.0, boyut: tuple[int, int] | None = None, duzen: str = "kes",
               ust_yazi: str | None = None, ust_anlar: tuple[bool, bool] = (True, True),
               bulanik: tuple[float, float] = (0.0, 0.0)) -> Path:
    """Tek parçayı 60 fps'e, hedef çözünürlüğe (`boyut`; yoksa DIKEY/GENIS), alt yazı/bip/ses karışımıyla kodlar.
    Dikeyde `duzen`: kes/sigdir ffmpeg filtresiyle, takip YOLO takibi + numpy kadrajıyla. `bulanik`: baştan ve
    sondan bulanıklaşan süreler (bulanık geçiş, `bulanik_araliklari`)."""
    seans, gecici = Path(seans), Path(gecici)
    kaynak = Y.kayitlar(seans) / parca["video"]
    bilgi = incele(kaynak)
    bas, sure, yavas = float(parca["bas"]), float(parca["sure"]), bool(parca.get("yavas"))
    ad = Path(hedef).stem
    W, H = boyut or (DIKEY if dikey else GENIS)
    kel = {iz: _kelimeler(seans, kaynak.stem, iz) for iz in (0, 1)}
    mik = mikrofon_var(bilgi)
    oyun = seans_oyunu(seans)

    girdi = ["-ss", bas, "-t", sure, "-i", kaynak]
    takipli = dikey and duzen == "takip"
    alt_bosluk = None
    if takipli:  # kadraj (takip + yumuşak uzaklaşma) numpy'da çizilir; ham video 0. giriş, ses 1. giriş
        takip = takip_et(kaynak, bas, sure, model, TAKIP_SINIFLARI[oyun.takip], oyun.ust_kirp)
        ham = dikey_ham_uret(kaynak, bas, sure, takip, gecici / f"{ad}.ham.mov", oyun.ust_kirp)
        girdi = ["-i", ham, *girdi]
        f = [f"[0:v]scale={W}:{H},setsar=1[s]"]
    elif dikey:
        f = [dikey_filtre(duzen, oyun.ust_kirp, (W, H))]
        if duzen in BANTLI:  # altyazı görüntünün altındaki bantta (ASS ölçüsü her zaman 1080x1920)
            alt_bosluk = sigdir_alt_bosluk((bilgi.genislik, bilgi.yukseklik), oyun.ust_kirp, DIKEY, duzen)
    else:
        k = oyun.ust_kirp
        f = [f"[0:v]fps=60,crop=iw:ih-{2 * k}:0:{k},scale={W}:{H},setsar=1[s]"]
    ai = 1 if takipli else 0
    son = "[s]"
    efektler = parca.get("efekt") or []
    if efektler:  # yakınlaşma altyazıdan önce: yazı büyümez (zaman girdi hızında)
        kat = 2 if yavas else 1
        zf, son = ef.zoom_filtresi([{**e, "t": e["t"] / kat} for e in efektler], sure, son, (W, H))
        if zf:
            f.append(zf)
    alt = parca.get("altyazi", True)  # True = iki iz, 0/1 = yalnız o iz, False/None = yok
    if alt is not False and alt is not None:
        izler = (0, 1) if alt is True else (int(alt),)
        tum = [k for iz in izler if iz == 0 or mik for k in kel[iz]]
        if any(bas <= k.bas < bas + sure for k in tum):
            ass_yaz(tum, bas, sure, gecici / f"{ad}.ass", dikey, sozluk, alt_bosluk)
            fontlar = ""
            if dikey and stil_aktif():  # kanal altyazı fontu libass'e verilir
                (gecici / "fontlar").mkdir(exist_ok=True)
                shutil.copy(stil_fontu("alt"), gecici / "fontlar" / stil_fontu("alt").name)
                fontlar = ":fontsdir=fontlar"
            f.append(f"{son}subtitles=filename={ad}.ass{fontlar}[alt]")
            son = "[alt]"
    if yavas:
        f.append(f"{son}setpts=2*PTS,fps=60[yv]")
        son = "[yv]"
    cikis_sure = round(sure * (2 if yavas else 1) * 60) / 60
    if efektler:  # zamanlı görseller ve tekrar yazıları (altyazının üstünde, üst yazının altında)
        bant = None
        if dikey and duzen in BANTLI:  # görseller görüntü bandının içinde (1920 ölçüsüne oran)
            h = bant_yuksekligi(duzen, (bilgi.genislik, bilgi.yukseklik), oyun.ust_kirp, DIKEY[0])
            m = DIKEY[1] * SIGDIR_MERKEZ_ORAN
            bant = ((m - h / 2) / DIKEY[1] + 0.01, (m + h / 2) / DIKEY[1] - 0.01)
        kat_ogeler = ef.katman_ogeleri(efektler, cikis_sure, (W, H), dikey, gecici, ad, bant)
        if kat_ogeler:
            kg, kf, son = ef.katman_filtresi(kat_ogeler, son, girdi.count("-i"), (W, H), cikis_sure)
            girdi += kg
            f += kf
    if dikey and (ust_yazi or baslik):  # üst yazı başta/sonda; başlık kartı aynı stilde, yalnız başta
        bant = None
        if duzen in BANTLI:  # görüntünün üstündeki siyah bant (1080 ölçüsünde)
            h = bant_yuksekligi(duzen, (bilgi.genislik, bilgi.yukseklik), oyun.ust_kirp, DIKEY[0])
            bant = DIKEY[1] * SIGDIR_MERKEZ_ORAN - h / 2
        pencere = ust_pencereleri(cikis_sure, *ust_anlar) if ust_yazi else [(0.0, min(BASLIK_SN, cikis_sure))]
        son = _ust_yazi_ekle(ust_yazi or baslik, girdi, f, son, gecici, ad, (W, H), bant, cikis_sure, pencere)
    elif baslik:
        boy = round(92 * W / DIKEY[0]) if dikey else round(120 * W / GENIS[0])
        (gecici / f"{ad}.baslik.txt").write_text(baslik_sar(baslik, boy, W * 0.9), encoding="utf-8",
                                                     newline="\n")  # \r\n drawtext'te boş satır olur
        f.append(f"{son}drawtext=fontfile=font.ttf:textfile={ad}.baslik.txt:expansion=none:fontsize={boy}:"
                 f"text_align=C:line_spacing={boy // 6}:"
                 f"fontcolor=white:borderw=8:bordercolor=black:x=(w-tw)/2:y=h*0.1:"
                 f"enable='lt(t,{BASLIK_SN})'[bs]")
        son = "[bs]"
    if giris_kararma:
        f.append(f"{son}fade=t=in:st=0:d={giris_kararma}[fg]")
        son = "[fg]"
    if cikis_kararma:
        f.append(f"{son}fade=t=out:st={cikis_sure - cikis_kararma:.4f}:d={cikis_kararma}[fc]")
        son = "[fc]"
    son = _bulanik_ekle(f, son, bulanik, cikis_sure)
    f.append(f"{son}format=yuv420p[v]")

    kapat = ef.kapat_araliklari(efektler, kel[0] + kel[1], bas, 2 if yavas else 1)
    sf, ses = _ses_filtresi(ai, kel, bas, sure, mik, sozluk, kapat)
    f += sf
    kar = (f"afade=t=in:st=0:d={giris_kararma}," if giris_kararma else "") + (
        f"afade=t=out:st={cikis_sure - cikis_kararma:.4f}:d={cikis_kararma}," if cikis_kararma else "")
    yv = 'asetrate=24000,aresample=48000,' if yavas else ''
    sesler = ef.ses_efektleri(efektler, cikis_sure)
    if sesler:  # efekt sesleri normal hızda, konuşma ağır çekimde olsa da
        f.append(f"{ses}{yv}anull[ak]")
        eg, efl = ef.ses_filtresi(sesler, "[ak]", girdi.count("-i"), "[ae]")
        girdi += eg
        f += efl
        f.append(f"[ae]{kar}apad[ao]")
    else:
        f.append(f"{ses}{yv}{kar}apad[ao]")

    _ff([*girdi, "-filter_complex", ";".join(f),
         "-map", "[v]", "-map", "[ao]", "-t", f"{cikis_sure:.4f}",
         *(ARA_VIDEO if dikey else _video_kodla(dikey)), *ARA_SES, Path(hedef).resolve()], cwd=gecici)
    return Path(hedef)


def _ust_yazi_ekle(metin: str, girdi: list, f: list, son: str, gecici: Path, ad: str, boyut: tuple[int, int],
                   bant: float | None, cikis_sure: float, pencereler: list[tuple[float, float]]) -> str:
    """Üst yazı katmanını (tools.stil.ust_yazi_png) `pencereler` içinde gösterir; pencere parça içinde başlıyor ya da
    bitiyorsa kısa saydamlık geçişiyle. `bant`: sigdir'de üstteki siyah bandın yüksekliği (1080 ölçüsünde): yazı
    bandın ortasına oturur, kararma çizilmez. Döner: yeni etiket."""
    W, H = boyut
    if bant is None:
        y, karart = UST_YAZI_Y, True
    else:
        yuk = ust_yazi_satir_sayisi(metin, UST_YAZI_PUNTO, DIKEY[0] * UST_YAZI_GENISLIK) * UST_YAZI_PUNTO * 1.15
        y, karart = max(GORUNUR_UST, round((bant - yuk) / 2)), False
    png = gecici / f"{ad}.ust.png"
    ust_yazi_png(metin, (W, H), UST_YAZI_PUNTO, DIKEY[0] * UST_YAZI_GENISLIK, y, karart).save(png)
    for j, (a, b) in enumerate(pencereler):
        mi = girdi.count("-i")
        girdi += ["-loop", "1", "-framerate", "60", "-t", f"{cikis_sure:.3f}", "-i", png]
        gecis = "".join(([f",fade=t=in:st={a:.3f}:d={UST_GECIS}:alpha=1"] if a > 0 else [])
                        + ([f",fade=t=out:st={b - UST_GECIS:.3f}:d={UST_GECIS}:alpha=1"] if b < cikis_sure else []))
        f.append(f"[{mi}:v]format=rgba{gecis}[uk{j}];"
                 f"{son}[uk{j}]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[uy{j}]")
        son = f"[uy{j}]"
    return son


def ust_pencereleri(cikis_sure: float, bas: bool, son: bool) -> list[tuple[float, float]]:
    """Üst yazının parça içindeki görünme aralıkları: videonun ilk UST_BAS_SN'si ve son UST_SON_SN'si."""
    p = ([(0.0, min(UST_BAS_SN, cikis_sure))] if bas else []) + (
        [(max(0.0, cikis_sure - UST_SON_SN), cikis_sure)] if son else [])
    if len(p) == 2 and p[1][0] <= p[0][1]:
        p = [(0.0, cikis_sure)]
    return p


def _mim_suresi(mim: Path, kesit: list[float] | None = None) -> float:
    """Araya giren mim klibinin süresi; video mimde `kesit` [bas, son] verilirse yalnız o aralık."""
    if kesit:
        return round((float(kesit[1]) - float(kesit[0])) * 60) / 60
    return MIM_GORSEL_SN if mim.suffix.lower() in GORSEL_UZANTI else round(incele(mim).sure * 60) / 60


def parca_mim_suresi(p: dict) -> float:
    """Parçanın ardına giren mimin süresi (`mim_kesit` dahil); mim yoksa 0."""
    return _mim_suresi(kanal().mimler / p["mim"], p.get("mim_kesit")) if p.get("mim") else 0.0


def _mim_kesit_dogrula(p: dict) -> None:
    kesit, mim = p["mim_kesit"], kanal().mimler / p["mim"] if p.get("mim") else None
    if mim is None or mim.suffix.lower() in GORSEL_UZANTI:
        raise ValueError(f"mim_kesit yalnız video mimde kullanılır: {p}")
    if not isinstance(kesit, (list, tuple)) or len(kesit) != 2:
        raise ValueError(f"mim_kesit [bas, son] olmalı: {p}")
    bas, son = float(kesit[0]), float(kesit[1])
    if not 0 <= bas < son:
        raise ValueError(f"mim_kesit bas < son olmalı (bas ≥ 0): {p}")
    if son > incele(mim).sure + 0.05:
        raise ValueError(f"mim_kesit mim süresini aşıyor ({incele(mim).sure:.2f} sn): {p}")


def _ek_suresi(p: dict) -> float:
    """Parçanın ardına giren kliplerin süresi: donmuş kare (`donma`) + mim."""
    ek = round(float(p["donma"]["sure"]) * 60) / 60 if p.get("donma") else 0.0
    return ek + parca_mim_suresi(p)


def donma_uret(parca: Path, kelime: str, sure: float, hedef: Path, dikey: bool, boyut: tuple[int, int],
               gecici: Path) -> Path:
    """Üretilmiş parçanın son karesini `sure` boyunca dondurur; ortada pop girişli tek kelime, ses sessiz."""
    W, H = boyut
    gecici = Path(gecici)
    kare = gecici / f"{Path(hedef).stem}_kare.png"
    _ff(["-sseof", "-0.25", "-i", parca, "-an", "-update", "1", kare])  # son çözülen kare kalır
    girdi = ["-loop", "1", "-framerate", "60", "-i", kare, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    f = f"[0:v]scale={W}:{H},setsar=1,fps=60"
    if kelime.strip():
        font = stil_fontu("ust") if stil_aktif() else Path(FONT)
        img = ef._yazi_gorseli(ef.turkce_buyuk(kelime.strip()), round(W * (0.11 if dikey else 0.09)),
                               (255, 255, 255, 255), 0, font)
        mov, kw, kh = ef._sprite_uret(img, sure, "pop", gecici / f"{Path(hedef).stem}_kelime.mov")
        y = round(H * sum(ef.DIKEY_BANT) / 2) if dikey else H // 2
        girdi += ["-i", mov]
        f += f"[dk];[dk][2:v]overlay=x={(W - kw) // 2}:y={y - kh // 2}:eof_action=pass"
    _ff([*girdi, "-filter_complex", f + ",format=yuv420p[v]", "-map", "[v]", "-map", "1:a",
         "-t", f"{round(sure * 60) / 60:.4f}", *(ARA_VIDEO if dikey else _video_kodla(dikey)), *ARA_SES, hedef])
    return hedef


def mim_uret(mim: Path, hedef: Path, dikey: bool, boyut: tuple[int, int] | None = None,
             kesit: list[float] | None = None) -> Path:
    """Kullanıcının gorseller/mim/ klasöründeki görseli (1.5 sn) ya da videoyu tam ekran parçaya çevirir;
    video mimde `kesit` [bas, son] verilirse yalnız o aralık girer."""
    W, H = boyut or (DIKEY if dikey else GENIS)
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,"
          f"setsar=1,fps=60,format=yuv420p")
    sessiz = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    if mim.suffix.lower() in GORSEL_UZANTI:
        sure = MIM_GORSEL_SN
        girdi = ["-loop", "1", "-framerate", "60", "-i", mim, *sessiz, "-map", "0:v", "-map", "1:a"]
    else:
        b = incele(mim)
        sure = _mim_suresi(mim, kesit) if kesit else round(b.sure * 60) / 60
        ss = ["-ss", f"{float(kesit[0]):.3f}"] if kesit else []
        girdi = ([*ss, "-i", mim, "-map", "0:v", "-map", "0:a:0"] if b.ses_iz
                 else [*ss, "-i", mim, *sessiz, "-map", "0:v", "-map", "1:a"])
    _ff([*girdi, "-vf", vf, "-af", "aresample=48000,aformat=channel_layouts=stereo,apad",
         "-t", f"{sure:.4f}", *(ARA_VIDEO if dikey else _video_kodla(dikey)), *ARA_SES, hedef])
    return hedef


def _konusma_zamani(seans: Path, parcalar: list[dict]) -> list[tuple[float, float]]:
    """Birleşik videonun zaman çizgisinde konuşulan aralıklar (müziği kısmak için), yakınlar birleşik."""
    t0, aralik = 0.0, []
    for p in parcalar:
        kaynak = Y.kayitlar(Path(seans)) / p["video"]
        kel = _kelimeler(seans, kaynak.stem, 0) + (_kelimeler(seans, kaynak.stem, 1)
                                                   if mikrofon_var(incele(kaynak)) else [])
        aralik += [(t0 + a, t0 + b) for a, b in _goreli(kel, float(p["bas"]), float(p["sure"]))]
        t0 += round(float(p["sure"]) * (2 if p.get("yavas") else 1) * 60) / 60
        t0 += _ek_suresi(p)
    birlesik: list[list[float]] = []
    for a, b in sorted(aralik):
        if birlesik and a - birlesik[-1][1] < 0.6:
            birlesik[-1][1] = max(birlesik[-1][1], b)
        else:
            birlesik.append([a, b])
    return [(a, b) for a, b in birlesik]


def _ses_suresi(yol: Path) -> float:
    r = subprocess.run([FF, "-hide_banner", "-i", str(yol)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        raise RuntimeError(f"Süre okunamadı: {yol}")
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


def _ort_ses_db(yol: Path, bas: float = 0.0, sure: float | None = None) -> float:
    """Dosyadaki ilk ses akışının (`bas`tan `sure` boyunca) ortalama seviyesi (dB, volumedetect)."""
    aralik = ["-ss", f"{bas:.3f}", *(["-t", f"{sure:.3f}"] if sure else [])]
    r = subprocess.run([FF, "-hide_banner", *aralik, "-i", str(yol), "-map", "0:a:0", "-af", "volumedetect", "-vn",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr)
    if not m:
        raise RuntimeError(f"Ses seviyesi okunamadı: {yol}")
    return float(m[1])


LOUDNORM = "loudnorm=I=-14:TP=-1.5:LRA=11"  # YouTube hedefi


def _loudnorm_olc(yol: Path) -> dict:
    r = subprocess.run([FF, "-hide_banner", "-i", str(yol), "-map", "0:a:0", "-af",
                        f"{LOUDNORM}:print_format=json", "-vn", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if not m:
        raise RuntimeError(f"Ses yüksekliği ölçülemedi: {yol}\n{r.stderr[-1500:]}")
    return json.loads(m[0])


def ses_lufs(yol: Path) -> float:
    """Dosyanın bütünleşik ses yüksekliği (LUFS)."""
    return float(_loudnorm_olc(yol)["input_i"])


def ses_normalle(girdi: Path, cikti: Path, dikey: bool = False, hizli: bool = False) -> Path:
    """İki geçişli loudnorm ile sesi −14 LUFS'e getirir; video akışı kopyalanır. `hizli`: ölçümsüz tek geçiş
    (taslak)."""
    if hizli:
        _ff(["-i", girdi, "-map", "0:v", "-map", "0:a:0", "-c:v", "copy", "-af", f"{LOUDNORM},aresample=48000",
             *_ses_kodla(dikey), cikti])
        return Path(cikti)
    o = _loudnorm_olc(girdi)
    af = (f"{LOUDNORM}:measured_I={o['input_i']}:measured_TP={o['input_tp']}:measured_LRA={o['input_lra']}"
          f":measured_thresh={o['input_thresh']}:offset={o['target_offset']}:linear=true,aresample=48000")
    _ff(["-i", girdi, "-map", "0:v", "-map", "0:a:0", "-c:v", "copy", "-af", af, *_ses_kodla(dikey), cikti])
    return Path(cikti)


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
    g = ef.FON_GECIS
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
        t0 += _ek_suresi(p) - mim  # donmuş kare mimden önce gelir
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


def _dolu_baslangic(dosya: Path, adim: float) -> float:
    """Şarkının yarım saniyelik ses seviyesi, şarkı ortancasının yarısına ilk ulaştığı an; `adim`ın katına yukarı
    yuvarlanır (vuruş ızgarası korunsun)."""
    raw = subprocess.run([FF, "-v", "error", "-i", str(dosya), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float64)
    pen = 4000  # 0.5 sn
    rms = np.sqrt(np.mean(x[:len(x) // pen * pen].reshape(-1, pen) ** 2, axis=1))
    if not len(rms) or rms.max() == 0:
        return 0.0
    ilk = int(np.argmax(rms >= 0.5 * np.median(rms))) * 0.5
    return math.ceil(ilk / adim - 1e-9) * adim


def muzik_dongu(dosya: Path, sure: float, bpm: float | None, hedef: Path) -> Path:
    """Müziği `sure` uzunluğunda 48 kHz stereo WAV'a çevirir; kısaysa çapraz geçişle döngüler. bpm verilirse tur
    uzunluğu ve geçiş vuruşun katıdır, böylece vuruş ızgarası (0. sn'den) turlar boyunca kaymaz."""
    m = _ses_suresi(dosya)
    stereo = "aresample=48000,aformat=channel_layouts=stereo"
    hedef = Path(hedef)
    if m >= sure:
        _ff(["-i", dosya, "-af", stereo, "-t", f"{sure:.4f}", *ARA_SES, hedef])
        return hedef
    v = 60.0 / float(bpm) if bpm else None
    if v:
        tur = max(math.floor((m - 1.0) / v), 2) * v
        gecis = min(max(round(2.0 / v), 1), int(round(tur / v)) - 1) * v
    else:
        tur = max(m - 1.0, m / 2)
        gecis = min(2.0, tur / 2)
    giris = _dolu_baslangic(dosya, v or 0.5)  # 2. turdan itibaren şarkının sessiz/yavaş girişi atlanır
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
    _ff(["-i", dosya, "-filter_complex", ";".join(f), "-map", son, "-t", f"{sure:.4f}", *ARA_SES, hedef])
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
    dongu = muzik_dongu(dosya, sure, muzik.get("bpm"), hedef.with_name(hedef.stem + ".dongu.wav"))
    kazanc = min(max(ref_db + muzik.get("alti_db", MUZIK_ALTI_DB) - _ort_ses_db(dosya), -40), 6)
    betik = hedef.with_name(hedef.stem + ".filtre.txt")  # uzun sohbette ifade Windows komut satırı sınırını aşar
    betik.write_text(_muzik_zinciri("[0:a]", sure, kazanc, konusma, "[m]", kisma, ek), encoding="utf-8")
    _ff(["-i", dongu, "-/filter_complex", betik, "-map", "[m]", "-t", f"{sure:.4f}", *ARA_SES, hedef])
    dongu.unlink()
    betik.unlink()
    return hedef


def _katmanlar(plan: dict, parcalar: list[dict], seans: Path, boyut: tuple[int, int], klasor: Path,
               dikey: bool) -> list[dict]:
    """Tetik görselleri + müzik künyesi (V4) — önizleme/derleme/Shorts ve Resolve paketi aynı listeyi kullanır."""
    kat = katmanlar_kur(parcalar, seans, plan.get("tetikler") or [], boyut, klasor, dikey=dikey,
                        elle=plan.get("tetik_elle") or [], haric=plan.get("tetik_haric") or [])
    kunye = (plan.get("muzik") or {}).get("kunye")
    if kunye:
        taban = DIKEY if dikey else GENIS
        punto = round((40 if dikey else 34) * boyut[0] / taban[0])
        dosya = yazi_png(kunye, Path(klasor) / "kunye.png", boyut, "ust_orta" if dikey else "sol_alt", punto,
                         ust_oran=KUNYE_DIKEY_UST)
        kat.append({"dosya": Path(dosya), "zaman": KUNYE_ARALIK[0], "sure": KUNYE_ARALIK[1] - KUNYE_ARALIK[0], "iz": 4})
    return kat


def _katman_filtresi(katmanlar: list[dict], ilk_giris: int) -> tuple[str, str]:
    """[0:v] üstüne tam kare PNG'leri verilen sırayla zaman pencerelerinde yakar; i. katman `ilk_giris + i`
    numaralı girdidir (girdiler aynı sırayla eklenmeli)."""
    son, f = "[0:v]", []
    for i, k in enumerate(katmanlar):
        a, b = k["zaman"], k["zaman"] + k["sure"]
        f.append(f"{son}[{ilk_giris + i}:v]overlay=0:0:eof_action=repeat:enable='between(t,{a:.3f},{b:.3f})'[k{i}]")
        son = f"[k{i}]"
    f.append(f"{son}format=yuv420p[v]")
    return ";".join(f), "[v]"


def bulanik_araliklari(parcalar: list[dict]) -> list[tuple[float, float]]:
    """Her parça için (baştan, sondan) bulanıklaşma süresi: `"gecis": "bulanik"` olan parçanın sonu ve sonraki
    parçanın başı bulanıklaşır. Son parçadan sonra kesim olmadığından onun `gecis`'i yok sayılır."""
    out = []
    for i, p in enumerate(parcalar):
        bas = BULANIK_SN if i > 0 and parcalar[i - 1].get("gecis") == "bulanik" else 0.0
        son = BULANIK_SN if i < len(parcalar) - 1 and p.get("gecis") == "bulanik" else 0.0
        out.append((bas, son))
    return out


def _bulanik_ekle(f: list[str], son: str, bulanik: tuple[float, float], cikis_sure: float) -> str:
    """Parçanın başında bulanıktan nete, sonunda netten bulanığa yumuşak geçiş (süre değişmez). Döner: yeni etiket."""
    bas, bit = bulanik
    if not (bas or bit):
        return son
    t0 = cikis_sure - bit
    k = "+".join(([f"clip(1-T/{bas:.4f},0,1)"] if bas else []) + ([f"clip((T-{t0:.4f})/{bit:.4f},0,1)"] if bit else []))
    pencere = "+".join(([f"lt(t,{bas:.4f})"] if bas else []) + ([f"gte(t,{t0:.4f})"] if bit else []))
    f.append(f"{son}split[bn][bk];[bk]gblur=sigma={BULANIK_SIGMA}:sigmaV=1:enable='{pencere}'[bb];"
             f"[bn][bb]blend=all_expr='A+(B-A)*({k})':enable='{pencere}'[bl]")
    return "[bl]"


def _bolum_uret(parcalar: list[dict], seans: Path, cikti: Path, dikey: bool, sozluk, baslik, model,
                gecici: Path, kararma: tuple[float, float] = (0.0, 0.0), muzik: dict | None = None,
                katmanlar: list[dict] | None = None, boyut: tuple[int, int] | None = None,
                kodla: list[str] | None = None, giris: Path | None = None, bitis: Path | None = None,
                duzen: str = "kes", taslak: bool = False, ust_yazi: str | None = None,
                teslim: tuple[int, int] | None = None) -> Path:
    """Parçaları üretip birleştirir; `giris`/`bitis` hazır klipleri (aynı biçim) başa/sona eklenir. Katman
    zamanları birleşik videoya göre verilir (giriş dahil). `teslim`: son kodlamada bu boyuta büyütülür ve hafif
    keskinleştirilir (ek kodlama kuşağı yok)."""
    gsn = incele(giris).sure if giris else 0.0
    bsn = incele(bitis).sure if bitis else 0.0
    dosyalar = [giris] if giris else []
    ilk = next((i for i, p in enumerate(parcalar) if not p.get("fragman")), 0)  # başlık fragmandan sonra
    bulaniklar = bulanik_araliklari(parcalar)
    for i, p in enumerate(sirala(parcalar, lambda p: parca_sure([p]), "parça", PARCA_PAYI)):
        d = gecici / f"p{i:03d}.mov"
        parca_uret(p, seans, d, dikey, sozluk, baslik if i == ilk else None, model, gecici,
                   kararma[0] if i == 0 else 0.0, kararma[1] if i == len(parcalar) - 1 else 0.0, boyut=boyut, duzen=duzen,
                   ust_yazi=ust_yazi if i in (ilk, len(parcalar) - 1) else None,
                   ust_anlar=(i == ilk, i == len(parcalar) - 1), bulanik=bulaniklar[i])
        dosyalar.append(d)
        if p.get("donma"):
            dd = gecici / f"p{i:03d}_donma.mov"
            dosyalar.append(donma_uret(d, p["donma"]["kelime"], float(p["donma"]["sure"]), dd, dikey,
                                       boyut or (DIKEY if dikey else GENIS), gecici))
        if p.get("mim"):
            m = gecici / f"p{i:03d}_mim.mov"
            dosyalar.append(mim_uret(kanal().mimler / p["mim"], m, dikey, boyut, p.get("mim_kesit")))
    if bitis:
        dosyalar.append(bitis)
    liste = gecici / "liste.txt"
    liste.write_text("".join(f"file '{d.resolve().as_posix()}'\n" for d in dosyalar), encoding="utf-8")
    ham = gecici / f"ham_{Path(cikti).stem}.mov"  # son adım: ses −14 LUFS'e normallenir
    if not muzik and not katmanlar and not teslim:
        vkod = (kodla or _video_kodla(True)) if dikey else ["-c:v", "copy"]
        _ff(["-f", "concat", "-safe", "0", "-i", liste, "-map", "0:v", "-map", "0:a", *vkod,
             *_ses_kodla(dikey), ham])
        return ses_normalle(ham, cikti, dikey, hizli=taslak)
    birlesik = gecici / "birlesik.mov"  # kopya birleştirme; müzik ve katmanlar sonra tek geçişte eklenir
    _ff(["-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", birlesik])
    sure = incele(birlesik).sure
    girdi, f, ses = ["-i", birlesik], [], "0:a"
    if muzik:
        aralik, kisma = muzik_araliklari(muzik, seans, parcalar)
        konusma = [(a + gsn, b + gsn) for a, b in aralik]
        fon = [(a + gsn, b + gsn, o) for a, b, o in ef.fon_araliklari(parcalar)]
        mw = muzik_wav_uret(muzik, konusma, sure, _ort_ses_db(birlesik, gsn, sure - gsn - bsn),  # kayıt kısmı
                            gecici / "muzik.wav", kisma, fon)
        girdi += ["-i", mw]
        f.append("[0:a][1:a]amix=inputs=2:duration=first:normalize=0[am]")
        ses = "[am]"
    if katmanlar:
        katmanlar = sorted(katmanlar, key=lambda k: (k["iz"], k["zaman"]))  # V2 altta, V4 üstte
        ilk = len(girdi) // 2
        for k in katmanlar:
            girdi += ["-i", k["dosya"]]
        vf, video = _katman_filtresi(katmanlar, ilk)
        f.append(vf)
        vkod = kodla or _video_kodla(dikey)
    elif dikey:  # ara parçalar kayıpsız: son kodlama burada
        video, vkod = "0:v", kodla or _video_kodla(True)
    else:
        video, vkod = "0:v", ["-c:v", "copy"]
    if teslim:
        f.append(f"{video if video.startswith('[') else f'[{video}]'}"
                 f"scale={teslim[0]}:{teslim[1]}:flags=lanczos,{TESLIM_KESKIN}[vt]")
        video = "[vt]"
        if vkod == ["-c:v", "copy"]:
            vkod = _video_kodla(dikey)
    if not f:
        f.append("[0:a]anull[an]")
        ses = "[an]"
    _ff([*girdi, "-filter_complex", ";".join(f), "-map", video, "-map", ses, *vkod, *_ses_kodla(dikey),
         "-t", f"{sure:.3f}", ham])
    return ses_normalle(ham, cikti, dikey, hizli=taslak)


def beat_hizala(parcalar: list[dict], bpm: float) -> list[dict]:
    """Parça sürelerini, birleşik videodaki her kesim müziğin vuruşuna (0. saniyeden başlayan ızgara) oturacak
    şekilde yuvarlar; her parça en az bir vuruş sürer. `"hizala": false` olan parçanın süresi (kareye yuvarlanıp)
    korunur, ızgara sonraki parçada devam eder (konuşmayı bölmemek için). Girdiyi değiştirmez; `bas` aynı kalır."""
    vurus = 60.0 / bpm
    onceki, yeni = 0, []  # kareler (60 fps): kesimler tam karede, sapma ≤ yarım kare
    toplam = 0.0
    for p in parcalar:
        kat = 2 if p.get("yavas") else 1
        if p.get("hizala", True) is False:
            kare = onceki + round(float(p["sure"]) * kat * 60)
            yeni.append({**p, "sure": (kare - onceki) / 60 / kat})
            onceki, toplam = kare, kare / 60
            continue
        toplam += float(p["sure"]) * kat
        bitis = max(round(toplam / vurus), round((onceki / 60 + vurus) / vurus)) * vurus
        kare = round(bitis * 60)
        yeni.append({**p, "sure": (kare - onceki) / 60 / kat})
        onceki = kare
        toplam = bitis
    return yeni


def derleme_parcalari(plan: dict, seans: Path) -> list[dict]:
    """Derlemenin son parça listesi: ölü kenarlar kırpılmış, kesimler müziğin vuruşuna oturmuş. Derleme,
    Resolve paketi ve yayın taslağı aynı listeyi kullanır."""
    parcalar = plan.get("derleme") or []
    if plan.get("olu_kirp", True):
        parcalar = olu_kirp(parcalar, seans)
    if (plan.get("muzik") or {}).get("bpm"):
        parcalar = beat_hizala(parcalar, float(plan["muzik"]["bpm"]))
    parcalar = ef.donma_bol(parcalar, plan.get("efektler"), "derleme")
    return ef.dagit(parcalar, plan.get("efektler"), "derleme", seans)


def uret(seans: Path, sansursuz: bool = False, sadece: str | None = None, onizleme: bool = False,
         shorts: list[str] | None = None, taslak: bool = False) -> list[Path]:
    """Kurgu planından derleme ve Shorts üretir. `onizleme=True`: yalnız derleme, 1280x720
    `cikti/onizleme_720p.mp4` (kurgu onayı için hızlı sürüm). `shorts`: yalnız bu adlı Shorts (derleme yok).
    `taslak`: Shorts 540x960 30 fps hızlı kodlamayla `cikti/taslak/`a (son çıktılara dokunmaz)."""
    if sadece not in (None, "derleme", "shorts"):
        raise ValueError("sadece: 'derleme' ya da 'shorts' olmalı")
    if onizleme:
        sadece = "derleme"
    if shorts or taslak:
        sadece = "shorts"
    seans = Path(seans).resolve()  # ffmpeg geçici klasörde çalışır: göreli yol bozulur
    plan = json_oku(seans / "kurgu.json")
    if shorts:
        adlar = [s["ad"] for s in plan.get("shorts", [])]
        if yok := [a for a in shorts if a not in adlar]:
            raise ValueError(f"Planda olmayan Short: {', '.join(yok)} (planda: {', '.join(adlar) or 'yok'})")
        plan = {**plan, "shorts": [s for s in plan["shorts"] if s["ad"] in shorts]}
    plan_dogrula(plan, seans)
    for u in plan_uyarilari(plan, seans):
        print(f"UYARI: {u}", flush=True)
    sozluk = None if sansursuz else sozluk_oku()
    ek = "_sansursuz" if sansursuz else ""
    ad = _dosya_adi(plan["baslik"])
    hedef = Y.secim(seans)  # önizleme ve taslaklar; son çıktılar Y.yukle altında
    hedef.mkdir(parents=True, exist_ok=True)
    sonuc: list[Path] = []
    uzun_var = sadece in (None, "derleme") and bool(plan.get("derleme"))
    isler = [("Uzun video", parca_sure(plan["derleme"]))] if uzun_var else []
    if sadece in (None, "shorts"):
        isler += [(f"Short: {s['ad']}", parca_sure(s["parcalar"])) for s in plan.get("shorts") or []]
    ilerle = pencereler(isler)
    with tempfile.TemporaryDirectory(prefix="carx_kurgu_") as g:
        gecici = Path(g)
        shutil.copy(FONT, gecici / "font.ttf")
        if uzun_var:
            ilerle(0)
            parcalar = derleme_parcalari(plan, seans)
            boyut = ONIZLEME if onizleme else GENIS
            baslik = None if plan.get("baslik_karti") is False else plan["baslik"]
            giris = (giris_uret(gecici / "giris.mov", boyut, _video_kodla(False))
                     if plan.get("giris", MARKA_VARSAYILAN) else None)
            bitis = (bitis_uret(gecici / "bitis.mov", boyut, _video_kodla(False))
                     if plan.get("bitis", MARKA_VARSAYILAN) else None)
            gsn = incele(giris).sure if giris else 0.0
            kat = [{**k, "zaman": k["zaman"] + gsn}
                   for k in _katmanlar(plan, parcalar, seans, boyut, gecici / "katman_derleme", False)]
            if onizleme:
                hafif_kod = kodlayici("hafif")
                vkod = hafif_kod[:hafif_kod.index("-c:a")]
                sonuc.append(_bolum_uret(parcalar, seans, hedef / f"onizleme_720p{ek}.mp4", False, sozluk, baslik,
                                         None, gecici, KARARMA_DERLEME, plan.get("muzik"), kat, boyut, vkod,
                                         giris=giris, bitis=bitis))
            else:
                uzun = Y.uzun(seans)
                uzun.mkdir(parents=True, exist_ok=True)
                kod4k = kodlayici("4k")
                genis = _bolum_uret(parcalar, seans, uzun / f"{ad}{ek}.mp4", False, sozluk,
                                    baslik, None, gecici, KARARMA_DERLEME, plan.get("muzik"), kat,
                                    kodla=kod4k[:kod4k.index("-c:a")], giris=giris, bitis=bitis,
                                    teslim=GENIS_TESLIM)
                sonuc.append(genis)
        if sadece in (None, "shorts") and plan.get("shorts"):
            takipli = any(s.get("duzen", "kes") == "takip" for s in plan["shorts"])
            model = model_yukle() if takipli else None  # YOLO yalnız takip düzeni için
            boyut = TASLAK_BOYUT if taslak else DIKEY
            if taslak:
                Y.taslak(seans).mkdir(parents=True, exist_ok=True)
            tkod = kodlayici("taslak")
            vkod = tkod[:tkod.index("-c:a")] if taslak else None
            for i, s in enumerate(plan["shorts"]):
                ilerle(i + uzun_var)
                if taslak:
                    out = Y.taslak(seans) / f"short_{_dosya_adi(s['ad'])}{ek}.mp4"
                else:
                    out = Y.short(seans, s["ad"]) / f"{_dosya_adi(s['ad'])}{ek}.mp4"
                    out.parent.mkdir(parents=True, exist_ok=True)
                muzik = s.get("muzik", plan.get("muzik"))  # Short'un kendi müziği planınkini ezer
                parcalar = s["parcalar"]
                if s.get("fragman", False) and (f := fragman_sec(parcalar, seans)):  # kanca ilk karede olaydır
                    parcalar = [f, *parcalar]
                elif s.get("dongu", kanal().dongu):  # fragmanlı Short'ta döngü anlamsız: kanca başta
                    parcalar = dongu_uygula(parcalar, seans)
                if (muzik or {}).get("bpm"):
                    parcalar = beat_hizala(parcalar, float(muzik["bpm"]))
                parcalar = ef.donma_bol(parcalar, plan.get("efektler"), "shorts")
                parcalar = ef.dagit(parcalar, plan.get("efektler"), "shorts", seans)
                kunyesiz = {k: v for k, v in muzik.items() if k != "kunye"} if muzik else None  # künye açıklamada
                kat = _katmanlar({**plan, "muzik": kunyesiz}, parcalar, seans, boyut, gecici / f"katman_short_{i}", True)
                baslik = None if s.get("ust_yazi") else s.get("baslik")  # üst yazı varken başlık kartı yok
                sonuc.append(_bolum_uret(parcalar, seans, out, True, sozluk, baslik, model,
                                         gecici, muzik=muzik, katmanlar=kat, duzen=s.get("duzen", "kes"),
                                         boyut=boyut, kodla=vkod, taslak=taslak, ust_yazi=s.get("ust_yazi"),
                                         teslim=None if taslak else DIKEY_TESLIM))
    return sonuc


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Kurgu planından video üretir.")
    ap.add_argument("seans", type=Path)
    ap.add_argument("--sansursuz", action="store_true")
    ap.add_argument("--sadece", choices=["derleme", "shorts"])
    ap.add_argument("--onizleme", action="store_true", help="yalnız derleme, 1280x720 cikti/onizleme_720p.mp4")
    ap.add_argument("--short", action="append", dest="shorts", metavar="AD", help="yalnız bu Short (tekrarlanabilir)")
    ap.add_argument("--taslak", action="store_true", help="Shorts 540x960 hızlı taslak, cikti/taslak/")
    a = ap.parse_args()
    for p in uret(a.seans, a.sansursuz, a.sadece, a.onizleme, a.shorts, a.taslak):
        print(p)
