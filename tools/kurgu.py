"""Kurgu planından (seans/kurgu.json) 4K derleme ve takipli dikey Shorts (1440x2560) üretir.

Kullanım: python -m tools.kurgu <seans> [--sansursuz] [--sadece derleme|shorts]
Çıktı: 3 - Yükle/Uzun video/<baslik>.mp4, 3 - Yükle/Shorts/<ad>/<ad>.mp4 (sansürsüzde _sansursuz eki);
taslak Shorts ve önizleme 2 - Seçim/ altında (düzen: tools/yollar.py)
"""
from __future__ import annotations

import argparse
import shutil
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools import yollar as Y
from tools.cizelge import bulanik_araliklari
from tools.dongu import dongu_uygula
from tools.efekt import dagit, donma_bol
from tools.ilerleme import PARCA_PAYI, parca_sure, pencereler, sirala
from tools.kanal import kanal
from tools.katman import yazi_png
from tools.klip import (ARA_SES, DIKEY, DIKEY_TESLIM, ETIKET, GENIS, GENIS_TESLIM, ONIZLEME,
                        TASLAK_BOYUT, TESLIM_KESKIN, ff_calistir, ses_kodla, video_kodla)
from tools.marka_video import bitis_uret, giris_uret
from tools.muzik import muzik_izi
from tools.onbellek import Onbellek, eskileri_sil, komut_anahtari
from tools.ortak import FONT, incele, json_oku, kodlayici
from tools.parca import donma_uret, mim_uret, parca_uret
from tools.plan import derleme_parcalari, plan_dogrula, plan_uyarilari
from tools.sansur import sozluk_oku
from tools.ses import ses_normalle
from tools.tespit import model_yukle
from tools.yollar import dosya_adi

KUNYE_ARALIK = (3.2, 9.2)  # müzik künyesi: ilk parçada başlıktan sonra görünür (saniye)
KARARMA_DERLEME = (0.5, 0.8)  # derlemede açılış kararmadan gelir, kapanış kararır (saniye)
ESZAMANLI = 2  # aynı anda kodlanan uzun video parçası
MARKA_VARSAYILAN = True  # derlemeye kanal girişi/bitişi; planda "giris"/"bitis": false kapatır


def kunye_katmani(plan: dict, boyut: tuple[int, int], klasor: Path) -> list[dict]:
    """Uzun videoya sabit yazı katmanları (müzik künyesi, V4); derleme ve Resolve paketi aynı listeyi kullanır.
    Short'ta künye videoya değil açıklamaya yazılır."""
    kunye = (plan.get("muzik") or {}).get("kunye")
    if not kunye:
        return []
    dosya = yazi_png(kunye, Path(klasor) / "kunye.png", boyut, round(34 * boyut[0] / GENIS[0]))
    return [{"dosya": Path(dosya), "zaman": KUNYE_ARALIK[0], "sure": KUNYE_ARALIK[1] - KUNYE_ARALIK[0], "iz": 4}]


def katmanlari_yak(katmanlar: list[dict], ilk_giris: int) -> tuple[str, str]:
    """[0:v] üstüne tam kare PNG'leri verilen sırayla zaman pencerelerinde yakar; i. katman `ilk_giris + i`
    numaralı girdidir (girdiler aynı sırayla eklenmeli)."""
    son, f = "[0:v]", []
    for i, k in enumerate(katmanlar):
        a, b = k["zaman"], k["zaman"] + k["sure"]
        f.append(f"{son}[{ilk_giris + i}:v]overlay=0:0:eof_action=repeat:enable='between(t,{a:.3f},{b:.3f})'[k{i}]")
        son = f"[k{i}]"
    f.append(f"{son}format=yuv420p[v]")
    return ";".join(f), "[v]"


def _concat_yolu(yol: Path) -> str:
    return Path(yol).resolve().as_posix().replace("'", "'\\''")


def _marka_klibi(uretici, ad: str, boyut: tuple[int, int], vkod: list[str], onbellek: Onbellek) -> Path:
    """Kanal girişi/bitişi önbellekten: kanal kimliği, boyut, kodlama ya da çizim kodu değişince yenilenir."""
    import tools.marka
    import tools.marka_video

    def yaz(y: Path) -> None:
        uretici(y, boyut, vkod)
        y.with_suffix(".png").unlink(missing_ok=True)  # bitişin ara karesi
    k = kanal()
    kimlik = ["-x", ad, boyut, *vkod, k.ad, k.slogan, k.serit, k.logo,
              "-i", tools.marka.__file__, "-i", tools.marka_video.__file__]
    return onbellek.al(komut_anahtari(kimlik), yaz)


def _bolum_uret(parcalar: list[dict], seans: Path, cikti: Path, dikey: bool, sozluk, baslik, model,
                gecici: Path, kararma: tuple[float, float] = (0.0, 0.0), muzik: dict | None = None,
                katmanlar: list[dict] | None = None, boyut: tuple[int, int] | None = None,
                kodla: list[str] | None = None, giris: Path | None = None, bitis: Path | None = None,
                duzen: str = "kes", taslak: bool = False, ust_yazi: str | None = None,
                teslim: tuple[int, int] | None = None, onbellek: Onbellek | None = None) -> Path:
    """Parçaları üretip birleştirir; `giris`/`bitis` hazır klipleri (aynı biçim) başa/sona eklenir. Katman
    zamanları birleşik videoya göre verilir (giriş dahil). `teslim`: son kodlamada bu boyuta büyütülür ve hafif
    keskinleştirilir (ek kodlama kuşağı yok). Yatayda üste binen katman yoksa parçalar baştan teslim boyutunda
    kodlanır ve birleştirmede kopyalanır (`onbellek` yalnız bu yolda); `giris`/`bitis` de o boyutta olmalı."""
    kopya = not dikey and not katmanlar
    pek = {"vkod": kodla, "onbellek": onbellek} if kopya and teslim else {"onbellek": onbellek} if kopya else {}
    pboyut = teslim if kopya and teslim else boyut  # donma ve mim klipleri
    gsn = incele(giris).sure if giris else 0.0
    bsn = incele(bitis).sure if bitis else 0.0
    dosyalar = [giris] if giris else []
    bulaniklar = bulanik_araliklari(parcalar)

    def parca_klipleri(i: int, p: dict) -> list[Path]:
        d = parca_uret(p, seans, gecici / f"p{i:03d}.mov", dikey, sozluk, baslik if i == 0 else None, model, gecici,
                       kararma[0] if i == 0 else 0.0, kararma[1] if i == len(parcalar) - 1 else 0.0, boyut=boyut,
                       duzen=duzen, ust_yazi=ust_yazi if i in (0, len(parcalar) - 1) else None,
                       ust_anlar=(i == 0, i == len(parcalar) - 1), bulanik=bulaniklar[i],
                       **pek, **({"teslim": teslim} if kopya and teslim else {}))
        klipler = [d]
        if p.get("donma"):
            klipler.append(donma_uret(d, p["donma"]["kelime"], float(p["donma"]["sure"]), gecici / f"d{i:03d}.mov",
                                      dikey, pboyut or (DIKEY if dikey else GENIS), gecici, **pek))
        if p.get("mim"):
            klipler.append(mim_uret(kanal().mimler / p["mim"], gecici / f"m{i:03d}.mov", dikey, pboyut,
                                    p.get("mim_kesit"), **pek))
        return klipler

    with ThreadPoolExecutor(ESZAMANLI if kopya else 1) as havuz:
        isler = [havuz.submit(parca_klipleri, i, p) for i, p in enumerate(parcalar)]
        try:
            for i, _ in enumerate(sirala(parcalar, lambda p: parca_sure([p]), "parça", 0.95 if kopya else PARCA_PAYI)):
                dosyalar += isler[i].result()
        except BaseException:
            havuz.shutdown(cancel_futures=True)
            raise
    if bitis:
        dosyalar.append(bitis)
    liste = gecici / "liste.txt"
    liste.write_text("".join(f"file '{_concat_yolu(d)}'\n" for d in dosyalar), encoding="utf-8")
    if kopya:  # görüntü hiç yeniden kodlanmaz; yalnız ses karıştırılır
        ses = gecici / "ses.wav"
        ff_calistir(["-f", "concat", "-safe", "0", "-i", liste, "-map", "0:a", *ARA_SES, ses])
        if muzik:
            with wave.open(str(ses)) as w:
                sure = w.getnframes() / w.getframerate()
            mw = muzik_izi(muzik, seans, parcalar, ses, sure, gsn, bsn, gecici)
            karisik = gecici / "karisik.wav"
            ff_calistir(["-i", ses, "-i", mw, "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:normalize=0[am]",
                 "-map", "[am]", *ARA_SES, karisik])
            ses = karisik
        return ses_normalle(ses, cikti, video=liste)
    ham = gecici / f"ham_{Path(cikti).stem}.mov"  # son adım: ses −14 LUFS'e normallenir
    if not muzik and not katmanlar and not teslim:
        vkod = (kodla or video_kodla(True)) if dikey else ["-c:v", "copy"]
        ff_calistir(["-f", "concat", "-safe", "0", "-i", liste, "-map", "0:v", "-map", "0:a", *vkod,
             *ses_kodla(dikey), ham])
        return ses_normalle(ham, cikti, dikey, hizli=taslak)
    birlesik = gecici / "birlesik.mov"  # kopya birleştirme; müzik ve katmanlar sonra tek geçişte eklenir
    ff_calistir(["-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", birlesik])
    sure = incele(birlesik).sure
    girdi, f, ses = ["-i", birlesik], [], "0:a"
    if muzik:
        mw = muzik_izi(muzik, seans, parcalar, birlesik, sure, gsn, bsn, gecici)
        girdi += ["-i", mw]
        f.append("[0:a][1:a]amix=inputs=2:duration=first:normalize=0[am]")
        ses = "[am]"
    if katmanlar:
        katmanlar = sorted(katmanlar, key=lambda k: (k["iz"], k["zaman"]))  # V2 altta, V4 üstte
        ilk = len(girdi) // 2
        for k in katmanlar:
            girdi += ["-i", k["dosya"]]
        vf, video = katmanlari_yak(katmanlar, ilk)
        f.append(vf)
        vkod = kodla or video_kodla(dikey)
    elif dikey:  # ara parçalar kayıpsız: son kodlama burada
        video, vkod = "0:v", kodla or video_kodla(True)
    else:
        video, vkod = "0:v", ["-c:v", "copy"]
    if teslim:
        f.append(f"{video if video.startswith('[') else f'[{video}]'}"
                 f"scale={teslim[0]}:{teslim[1]}:flags=lanczos,{TESLIM_KESKIN}[vt]")
        video = "[vt]"
        if vkod == ["-c:v", "copy"]:
            vkod = video_kodla(dikey)
    if not f:
        f.append("[0:a]anull[an]")
        ses = "[an]"
    ff_calistir([*girdi, "-filter_complex", ";".join(f), "-map", video, "-map", ses, *vkod, *ses_kodla(dikey),
         "-t", f"{sure:.3f}", ham])
    return ses_normalle(ham, cikti, dikey, hizli=taslak)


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
    ad = dosya_adi(plan["baslik"])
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
            kat = kunye_katmani(plan, boyut, gecici / "katman")
            kod4k = kodlayici("4k")
            vkod4k = kod4k[:kod4k.index("-c:a")]
            mboyut, mkod = boyut, video_kodla(False)
            if not onizleme and not kat:  # parçalar baştan 4K, son birleştirme kopya
                vkod4k += ETIKET
                mboyut, mkod = GENIS_TESLIM, vkod4k
            eskileri_sil(seans.parent, seans)
            onb = Onbellek(Y.arac(seans) / Y.PARCA / ("onizleme" if onizleme else "uzun"))
            giris = (_marka_klibi(giris_uret, "giris", mboyut, mkod, onb)
                     if plan.get("giris", MARKA_VARSAYILAN) else None)
            bitis = (_marka_klibi(bitis_uret, "bitis", mboyut, mkod, onb)
                     if plan.get("bitis", MARKA_VARSAYILAN) else None)
            gsn = incele(giris).sure if giris else 0.0
            kat = [{**k, "zaman": k["zaman"] + gsn} for k in kat]
            if onizleme:
                hafif_kod = kodlayici("hafif")
                vkod = hafif_kod[:hafif_kod.index("-c:a")]
                sonuc.append(_bolum_uret(parcalar, seans, hedef / f"onizleme_720p{ek}.mp4", False, sozluk, baslik,
                                         None, gecici, KARARMA_DERLEME, plan.get("muzik"), kat, boyut, vkod,
                                         giris=giris, bitis=bitis, onbellek=onb))
            else:
                uzun = Y.uzun(seans)
                uzun.mkdir(parents=True, exist_ok=True)
                genis = _bolum_uret(parcalar, seans, uzun / f"{ad}{ek}.mp4", False, sozluk,
                                    baslik, None, gecici, KARARMA_DERLEME, plan.get("muzik"), kat,
                                    kodla=vkod4k, giris=giris, bitis=bitis, teslim=GENIS_TESLIM, onbellek=onb)
                sonuc.append(genis)
            onb.temizle()
            print(f"Yeni kodlanan klip: {onb.yeni}, önbellekten: {len(onb.kullanilan) - onb.yeni}", flush=True)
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
                    out = Y.taslak(seans) / f"short_{dosya_adi(s['ad'])}{ek}.mp4"
                else:
                    out = Y.short(seans, s["ad"]) / f"{dosya_adi(s['ad'])}{ek}.mp4"
                    out.parent.mkdir(parents=True, exist_ok=True)
                muzik = s.get("muzik", plan.get("muzik"))  # Short'un kendi müziği planınkini ezer
                parcalar = s["parcalar"]
                if s.get("dongu", kanal().dongu):
                    parcalar = dongu_uygula(parcalar, seans)
                parcalar = donma_bol(parcalar, plan.get("efektler"), "shorts")
                parcalar = dagit(parcalar, plan.get("efektler"), "shorts", seans)
                baslik = None if s.get("ust_yazi") else s.get("baslik")  # üst yazı varken başlık kartı yok
                sonuc.append(_bolum_uret(parcalar, seans, out, True, sozluk, baslik, model,
                                         gecici, muzik=muzik, duzen=s.get("duzen", "kes"),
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
