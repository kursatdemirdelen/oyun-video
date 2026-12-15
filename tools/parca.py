"""Tek parçanın klibi: kadraj, altyazı, efektler, üst yazı, ses; araya giren mim ve donmuş kare klipleri."""
from __future__ import annotations

import shutil
from pathlib import Path

from PIL import ImageFont

from tools import yollar as Y
from tools.altyazi import ass_yaz
from tools.cizelge import GORSEL_UZANTI, MIM_GORSEL_SN, mim_suresi
from tools.dikey import BANTLI, SIGDIR_MERKEZ_ORAN, bant_yuksekligi, dikey_filtre, dikey_ham_uret, sigdir_alt_bosluk
from tools.efekt import kapat_araliklari
from tools.efekt_gorsel import (DIKEY_BANT, katman_filtresi, katman_ogeleri, sprite_uret, yazi_gorseli, zoom_filtresi)
from tools.efekt_ses import ses_efektleri, ses_filtresi
from tools.kanal import TAKIP_SINIFLARI, seans_oyunu
from tools.kelimeler import kelimeleri_oku
from tools.klip import ARA_SES, DIKEY, GENIS, ara_video, ff_calistir, klip_yaz, tam_kare, tam_ses, teslim_filtresi
from tools.onbellek import Onbellek
from tools.ortak import FONT, incele, mikrofon_var
from tools.plan import UST_YAZI_GENISLIK, UST_YAZI_PUNTO
from tools.ses import konusma_filtresi
from tools.stil import stil_aktif, stil_fontu, tr_buyuk, ust_yazi_png, ust_yazi_satir_sayisi
from tools.tespit import takip_et

BASLIK_SN = 2.8
UST_YAZI_Y, GORUNUR_UST = 180, 150  # kes/takip: yazının üst kenarı; Shorts ızgarasında görünen bandın başı
UST_BAS_SN, UST_SON_SN, UST_GECIS = 3.0, 2.0, 0.3  # üst yazı başta/sonda görünür (döngüde başa bağlanır)
BULANIK_SIGMA = 40  # yatay bulanıklık (dikey çok hafif): hareketli kamera hissi


def baslik_sar(metin: str, boy: int, genislik: float) -> str:
    """Başlığı FONT'la `boy` puntoda `genislik` pikseli aşmayacak satırlara böler (kelime sınırından)."""
    f = ImageFont.truetype(FONT, boy)
    satirlar: list[str] = []
    for k in metin.split():
        if satirlar and f.getlength(f"{satirlar[-1]} {k}") <= genislik:
            satirlar[-1] += f" {k}"
        else:
            satirlar.append(k)
    return "\n".join(satirlar)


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
    kel = {iz: kelimeleri_oku(seans, kaynak.stem, iz) for iz in (0, 1)}
    kapat = kapat_araliklari(parca.get("efekt") or [], kel[0] + kel[1], bas)
    f, ses = konusma_filtresi(0, kel, a0, uzunluk, mikrofon_var(bilgi), sozluk, kapat)
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    ff_calistir(["-ss", f"{a0:.4f}", "-t", f"{uzunluk:.4f}", "-i", kaynak, "-filter_complex", ";".join(f) + f";{ses}aresample=async=1:first_pts=0,apad[ao]",  # AAC ön dolgusu: baş sessizlikle
         "-map", "[ao]", "-t", f"{uzunluk:.4f}", *ARA_SES, hedef.resolve()])
    return {"ses": hedef, "ses_bas": round(bas - a0, 4), "ses_sure": uzunluk}


def parca_uret(parca: dict, seans: Path, hedef: Path, dikey: bool, sozluk: list[str] | None,
               baslik: str | None, model, gecici: Path, giris_kararma: float = 0.0,
               cikis_kararma: float = 0.0, boyut: tuple[int, int] | None = None, duzen: str = "kes",
               ust_yazi: str | None = None, ust_anlar: tuple[bool, bool] = (True, True),
               bulanik: tuple[float, float] = (0.0, 0.0), vkod: list[str] | None = None,
               teslim: tuple[int, int] | None = None, onbellek: Onbellek | None = None) -> Path:
    """Tek parçayı 60 fps'e, hedef çözünürlüğe (`boyut`; yoksa DIKEY/GENIS), alt yazı/bip/ses karışımıyla kodlar.
    Dikeyde `duzen`: kes/sigdir ffmpeg filtresiyle, takip YOLO takibi + numpy kadrajıyla. `bulanik`: baştan ve
    sondan bulanıklaşan süreler (bulanık geçiş, `bulanik_araliklari`). `teslim`: kurgu ölçüsünde hazırlanan kare en
    sonda bu boyuta büyütülür. Dönen yol önbellekten gelebilir (`hedef` değil)."""
    seans, gecici = Path(seans), Path(gecici)
    kaynak = Y.kayitlar(seans) / parca["video"]
    bilgi = incele(kaynak)
    bas, sure, yavas = float(parca["bas"]), float(parca["sure"]), bool(parca.get("yavas"))
    ad = Path(hedef).stem
    W, H = boyut or (DIKEY if dikey else GENIS)
    kel = {iz: kelimeleri_oku(seans, kaynak.stem, iz) for iz in (0, 1)}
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
        zf, son = zoom_filtresi([{**e, "t": e["t"] / kat} for e in efektler], sure, son, (W, H))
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
        kat_ogeler = katman_ogeleri(efektler, cikis_sure, (W, H), dikey, gecici, ad, bant)
        if kat_ogeler:
            kg, kf, son = katman_filtresi(kat_ogeler, son, girdi.count("-i"), (W, H), cikis_sure)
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
    buyut = f"{teslim_filtresi(teslim)}," if teslim else ""
    f.append(f"{son}{tam_kare(cikis_sure)},{buyut}format=yuv420p[v]")

    kapat = kapat_araliklari(efektler, kel[0] + kel[1], bas, 2 if yavas else 1)
    sf, ses = konusma_filtresi(ai, kel, bas, sure, mik, sozluk, kapat)
    f += sf
    kar = (f"afade=t=in:st=0:d={giris_kararma}," if giris_kararma else "") + (
        f"afade=t=out:st={cikis_sure - cikis_kararma:.4f}:d={cikis_kararma}," if cikis_kararma else "")
    yv = 'asetrate=24000,aresample=48000,' if yavas else ''
    sesler = ses_efektleri(efektler, cikis_sure)
    if sesler:  # efekt sesleri normal hızda, konuşma ağır çekimde olsa da
        f.append(f"{ses}{yv}anull[ak]")
        eg, efl = ses_filtresi(sesler, "[ak]", girdi.count("-i"), "[ae]")
        girdi += eg
        f += efl
        f.append(f"[ae]{kar}{tam_ses(cikis_sure)}[ao]")
    else:
        f.append(f"{ses}{yv}{kar}{tam_ses(cikis_sure)}[ao]")

    return klip_yaz([*girdi, "-filter_complex", ";".join(f),
                      "-map", "[v]", "-map", "[ao]", "-t", f"{cikis_sure:.6f}",
                      *(vkod or ara_video(dikey)), *ARA_SES], hedef, onbellek, gecici)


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


def donma_uret(parca: Path, kelime: str, sure: float, hedef: Path, dikey: bool, boyut: tuple[int, int],
               gecici: Path, vkod: list[str] | None = None, onbellek: Onbellek | None = None) -> Path:
    """Üretilmiş parçanın son karesini `sure` boyunca dondurur; ortada pop girişli tek kelime, ses sessiz."""
    W, H = boyut
    gecici = Path(gecici)
    kare = gecici / f"{Path(hedef).stem}_kare.png"
    ff_calistir(["-sseof", "-0.25", "-i", parca, "-an", "-update", "1", kare])  # son çözülen kare kalır
    girdi = ["-loop", "1", "-framerate", "60", "-i", kare, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    f = f"[0:v]scale={W}:{H},setsar=1,fps=60"
    if kelime.strip():
        font = stil_fontu("ust") if stil_aktif() else Path(FONT)
        img = yazi_gorseli(tr_buyuk(kelime.strip()), round(W * (0.11 if dikey else 0.09)),
                               (255, 255, 255, 255), 0, font)
        mov, kw, kh = sprite_uret(img, sure, "pop", gecici / f"{Path(hedef).stem}_kelime.mov")
        y = round(H * sum(DIKEY_BANT) / 2) if dikey else H // 2
        girdi += ["-i", mov]
        f += f"[dk];[dk][2:v]overlay=x={(W - kw) // 2}:y={y - kh // 2}:eof_action=pass"
    return klip_yaz([*girdi, "-filter_complex", f + ",format=yuv420p[v]", "-map", "[v]", "-map", "1:a", "-af", tam_ses(sure),
                      "-t", f"{round(sure * 60) / 60:.6f}", *(vkod or ara_video(dikey)), *ARA_SES],
                     hedef, onbellek, gecici)


def mim_uret(mim: Path, hedef: Path, dikey: bool, boyut: tuple[int, int] | None = None,
             kesit: list[float] | None = None, vkod: list[str] | None = None,
             onbellek: Onbellek | None = None) -> Path:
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
        sure = mim_suresi(mim, kesit) if kesit else round(b.sure * 60) / 60
        ss = ["-ss", f"{float(kesit[0]):.3f}"] if kesit else []
        girdi = ([*ss, "-i", mim, "-map", "0:v", "-map", "0:a:0"] if b.ses_iz
                 else [*ss, "-i", mim, *sessiz, "-map", "0:v", "-map", "1:a"])
    return klip_yaz([*girdi, "-vf", f"{vf},{tam_kare(sure)}", "-af", f"aformat=channel_layouts=stereo,{tam_ses(sure)}",
                      "-t", f"{round(sure * 60) / 60:.6f}", *(vkod or ara_video(dikey)), *ARA_SES], hedef, onbellek)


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
