"""Konuşma bölümleri: sohbet ağırlıklı kayıtları duraklamalardan paragraflara böler, nefes (konuşmasız) anlarını
bulur. Claude paragrafları konulara göre `onizleme/bolumler.json`'da gruplar; uzun video ve Short'lar bölümlerden
kurulur. Az konuşulan kayıtlar eski aday listesine (tools.adaylar) düşer."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.ortak import Kelime, json_oku, json_yaz, videolar

DURAKLAMA = 0.8  # sn: paragraf bu boşlukta bölünür (paragraf PARAGRAF_MIN'i doldurduysa)
PARAGRAF_MIN = 20
PARAGRAF_ZORLA = 60  # duraklama olmasa da paragraf bu süreyi aşmaz
NEFES_MIN = 6  # sn: bu kadar konuşmasız aralık nefes adayıdır; paragraf da burada her zaman bölünür
NEFES_SN = 3
YOGUNLUK_ESIK = 20  # kelime/dk: altındaki kayıt eski aday listesine düşer
PAY = 0.3  # sn: bölüm sınırının paragraf sınırından payı
SESSIZ_KISALT = 2.0  # sn: bölüm içinde bundan uzun konuşmasız yer kısaltılır
SESSIZ_KALAN = 0.5  # sn: kısaltılan yerden kalan (iki yana yarısı)
MENU_ESIK = 0.3  # araç güveni (adaylar.menu_filtresi ile aynı)


@dataclass
class Paragraf:
    no: int
    video: str
    bas: float
    son: float
    satirlar: list[tuple[str, str]]


def _etiket(iz: int, mik_iz: int | None) -> str:
    return "Mikrofon" if mik_iz is not None and iz == mik_iz else "Sistem"


def _paragraf(no: int, video: str, kel: list[Kelime], mik_iz: int | None) -> Paragraf:
    satirlar: list[tuple[str, str]] = []
    for k in kel:
        e = _etiket(k.iz, mik_iz)
        if satirlar and satirlar[-1][0] == e:
            satirlar[-1] = (e, f"{satirlar[-1][1]} {k.metin}")
        else:
            satirlar.append((e, k.metin))
    return Paragraf(no, video, kel[0].bas, max(k.son for k in kel), satirlar)


def paragraflar_cikar(kelimeler: list[Kelime], video: str, ilk_no: int, mik_iz: int | None) -> list[Paragraf]:
    """Kelimeleri (iki iz) zaman sırasıyla paragraflara böler: PARAGRAF_MIN dolduktan sonra ilk DURAKLAMA'da,
    NEFES_MIN'lik sessizlikte her zaman, PARAGRAF_ZORLA'yı aşacaksa kelime sınırında."""
    out: list[Paragraf] = []
    grup: list[Kelime] = []
    son = 0.0
    for k in sorted(kelimeler, key=lambda x: x.bas):
        if grup:
            bosluk, sure = k.bas - son, son - grup[0].bas
            if (bosluk >= NEFES_MIN or (sure >= PARAGRAF_MIN and bosluk >= DURAKLAMA)
                    or k.son - grup[0].bas > PARAGRAF_ZORLA):
                out.append(_paragraf(ilk_no + len(out), video, grup, mik_iz))
                grup = []
        grup.append(k)
        son = k.son if len(grup) == 1 else max(son, k.son)
    if grup:
        out.append(_paragraf(ilk_no + len(out), video, grup, mik_iz))
    return out


def _sessizlikler(kelimeler: list[Kelime], sure: float) -> list[tuple[float, float]]:
    out, t = [], 0.0
    for k in sorted(kelimeler, key=lambda x: x.bas):
        if k.bas - t >= NEFES_MIN:
            out.append((t, k.bas))
        t = max(t, k.son)
    if sure - t >= NEFES_MIN:
        out.append((t, sure))
    return out


def nefes_adaylari(kelimeler: list[Kelime], oz: dict, arac: list[float], video: str, sure: float) -> list[dict]:
    """≥ NEFES_MIN sn konuşmasız aralıklar (menü/araçsız olanlar hariç); `nefes_bas`: aralıkta hareketin en
    yüksek olduğu NEFES_SN'lik pencerenin başı."""
    adim = oz["adim"]
    hareket = np.asarray(oz["motion"], dtype=np.float32)
    w = int(round(NEFES_SN / adim))
    out = []
    for a, b in _sessizlikler(kelimeler, sure):
        if arac:
            parca = arac[int(a):max(int(a) + 1, int(np.ceil(b)))]
            if not parca or float(np.mean(parca)) < MENU_ESIK:
                continue
        i0, i1 = int(np.ceil(a / adim - 1e-9)), int(np.floor((b - NEFES_SN) / adim + 1e-9))
        if i1 < i0 or i0 + w > len(hareket):
            nefes = a
        else:
            i1 = min(i1, len(hareket) - w)
            ort = [float(hareket[i:i + w].mean()) for i in range(i0, i1 + 1)]
            nefes = (i0 + int(np.argmax(ort))) * adim
        out.append({"video": video, "bas": round(a, 3), "son": round(b, 3), "nefes_bas": round(nefes, 3)})
    return out


def konusma_yogunlugu(kelimeler: list[Kelime], sure: float) -> float:
    return len(kelimeler) / (sure / 60) if sure > 0 else 0.0


class BolumHatasi(ValueError):
    pass


@dataclass
class Bolum:
    no: int
    baslik: str
    ozet: str
    video: str
    bas: float
    son: float
    paragraflar: tuple[int, int]


def _kayit_suresi(seans: Path, video: str) -> float:
    oz = json_oku(Y.arac(Path(seans)) / f"{Path(video).stem}.ozellik.json")
    return len(oz["loud"]) * oz["adim"]


def bolumleri_oku(seans: Path) -> list[Bolum]:
    """Claude'un yazdığı `onizleme/bolumler.json`'u paragraflara göre doğrular ve zamanlara çevirir (bölüm sırası
    dosyadaki sıra). Hatalı girdide anlaşılır BolumHatasi."""
    o = Y.secim(Path(seans))
    yol = o / "bolumler.json"
    if not yol.exists():
        raise BolumHatasi(f"{yol} yok: önce Claude konusma.md'den bolumler.json yazmalı")
    par = {p["no"]: p for p in json_oku(o / "paragraflar.json")}
    out: list[Bolum] = []
    kullanilan: dict[int, int] = {}
    sureler: dict[str, float] = {}
    for d in json_oku(yol):
        no = d.get("no")
        if not isinstance(no, int) or any(b.no == no for b in out):
            raise BolumHatasi(f"bölüm no geçersiz ya da tekrar: {no!r}")
        if not str(d.get("baslik", "")).strip():
            raise BolumHatasi(f"bölüm {no}: başlık boş")
        try:
            a, b = (int(x) for x in d["paragraflar"])
        except (KeyError, TypeError, ValueError):
            raise BolumHatasi(f"bölüm {no}: 'paragraflar' [ilk, son] olmalı") from None
        if a > b:
            raise BolumHatasi(f"bölüm {no}: paragraf aralığı ters ({a} > {b})")
        for x in (a, b):
            if x not in par:
                raise BolumHatasi(f"bölüm {no}: paragraf {x} yok (paragraflar 1–{max(par, default=0)})")
        if par[a]["video"] != par[b]["video"]:
            raise BolumHatasi(f"bölüm {no}: paragraflar {a}–{b} iki ayrı kayda yayılıyor; bölüm tek kayıtta olmalı")
        for x in range(a, b + 1):
            if x in kullanilan:
                raise BolumHatasi(f"bölüm {no}: paragraf {x} bölüm {kullanilan[x]} ile çakışıyor")
            kullanilan[x] = no
        video = par[a]["video"]
        if video not in sureler:
            sureler[video] = _kayit_suresi(seans, video)
        out.append(Bolum(no, str(d["baslik"]).strip(), str(d.get("ozet", "")).strip(), video,
                         round(max(par[a]["bas"] - PAY, 0.0), 3), round(min(par[b]["son"] + PAY, sureler[video]), 3),
                         (a, b)))
    return out


def _sure(sn: float) -> str:
    s = int(round(sn))
    return f"{s // 60}:{s % 60:02d}"


def bolum_onizleme_uret(seans: Path) -> Path:
    """Her bölüm için `onizleme/bolum_<no>.jpg` (5 kare) ve `.mp4` (480p, iki iz karışık); `bolumler.md` listesi."""
    from tools.adaylar import onizleme_kare_ve_klip
    from tools.kanal import seans_oyunu
    from tools.ortak import incele, mikrofon_var
    seans = Path(seans)
    hedef = Y.secim(seans)
    bolumler = bolumleri_oku(seans)
    k = seans_oyunu(seans).ust_kirp
    s = ["| No | Kayıt | Zaman | Süre | Başlık | Özet |", "|---|---|---|---|---|---|"]
    mik: dict[str, bool] = {}
    for b in bolumler:
        kaynak = Y.kayitlar(seans) / b.video
        if b.video not in mik:
            mik[b.video] = mikrofon_var(incele(kaynak))
        onizleme_kare_ve_klip(kaynak, b.bas, b.son - b.bas, hedef, f"bolum_{b.no:02d}", k, genislik=854, crf=30,
                              iki_iz=mik[b.video])
        baslik, ozet = (x.replace("|", "/") for x in (b.baslik, b.ozet))
        s.append(f"| {b.no} | {kisa_ad(b.video)} | {_dk(b.bas)}–{_dk(b.son)} | {_sure(b.son - b.bas)} "
                 f"| {baslik} | {ozet} |")
    s += ["", f"Toplam: {_sure(sum(b.son - b.bas for b in bolumler))}"]
    md = hedef / "bolumler.md"
    md.write_text("\n".join(s) + "\n", encoding="utf-8")
    return md


def _nefes(nefesler: list[dict], onceki: Bolum, sonraki: Bolum) -> float | None:
    """İki bölüm arasındaki ilk nefes adayından NEFES_SN'lik pencerenin başı; pencere iki bölüme taşmaz."""
    for n in nefesler:
        if n["video"] != onceki.video:
            continue
        alt, ust = max(n["bas"], onceki.son), min(n["son"], sonraki.bas) - NEFES_SN
        if ust >= alt:
            return round(min(max(n["nefes_bas"], alt), ust), 3)
    return None


def _kayit_kelimeleri(seans: Path, video: str) -> list[Kelime]:
    a = Y.arac(Path(seans))
    kel: list[Kelime] = []
    for iz in (0, 1):
        p = a / f"{Path(video).stem}.iz{iz}.kelimeler.json"
        if p.exists():
            kel += [Kelime(**d) for d in json_oku(p)]
    return kel


def _bolum_parcalari(b: Bolum, kelimeler: list[Kelime] | None) -> list[dict]:
    """Bölümün derleme parçaları; `kelimeler` verilirse içindeki SESSIZ_KISALT'tan uzun konuşmasız yerler
    SESSIZ_KALAN'a kısaltılır (parçalar aynı `bolum` no'sunu taşır)."""
    sinirlar = [b.bas]
    if kelimeler:
        yari = SESSIZ_KALAN / 2
        son = None
        for k in sorted((k for k in kelimeler if b.bas <= k.bas and k.son <= b.son), key=lambda k: k.bas):
            if son is not None and k.bas - son >= SESSIZ_KISALT:
                sinirlar += [son + yari, k.bas - yari]
            son = k.son if son is None else max(son, k.son)
    sinirlar.append(b.son)
    return [{"video": b.video, "bas": round(a, 3), "sure": round(c - a, 3), "altyazi": False, "hizala": False,
             "bolum": b.no} for a, c in zip(sinirlar[::2], sinirlar[1::2])]  # vuruşa hizalama son heceyi keserdi


def derleme_kur(seans: Path, nolar: list[int], sessiz_kisalt: bool = True) -> list[dict]:
    """Seçilen bölümlerden `derleme` parçaları, verilen sırayla. Sırada art arda iki bölüm aynı kayıttaysa,
    ikincisi zamanda ileriyse ve arada nefes adayı varsa araya NEFES_SN'lik konuşmasız parça girer.
    `sessiz_kisalt`: bölüm içindeki uzun sessizlikler kısaltılır."""
    bolumler = {b.no: b for b in bolumleri_oku(seans)}
    eksik = [n for n in nolar if n not in bolumler]
    if eksik:
        raise BolumHatasi(f"olmayan bölüm: {', '.join(map(str, eksik))} (bölümler: {', '.join(map(str, bolumler))})")
    yol = Y.secim(Path(seans)) / "nefes.json"
    nefesler = json_oku(yol) if yol.exists() else []
    out: list[dict] = []
    onceki: Bolum | None = None
    kelimeler: dict[str, list[Kelime]] = {}
    for n in nolar:
        b = bolumler[n]
        if onceki and onceki.video == b.video and b.bas > onceki.son:
            t = _nefes(nefesler, onceki, b)
            if t is not None:
                out.append({"video": b.video, "bas": t, "sure": NEFES_SN, "altyazi": False})
        if sessiz_kisalt and b.video not in kelimeler:
            kelimeler[b.video] = _kayit_kelimeleri(seans, b.video)
        out += _bolum_parcalari(b, kelimeler.get(b.video))
        onceki = b
    return out


def derleme_yaz(seans: Path, nolar: list[int], sessiz_kisalt: bool = True) -> Path:
    """`kurgu.json`'un `derleme`'sini seçilen bölümlerle yazar, ölü kırpma kapalı. Başlık, Short'lar ve müzik
    korunur; müziğin konuşmada susması (`muzik.konusmada = "sus"`) müziğe göre seçilir, burada yazılmaz."""
    yol = Path(seans) / "kurgu.json"
    plan = json_oku(yol) if yol.exists() else {"baslik": "", "derleme": [], "shorts": []}
    plan["derleme"] = derleme_kur(seans, nolar, sessiz_kisalt)
    plan["olu_kirp"] = False
    json_yaz(yol, plan)
    return yol


KESIM_KARE_GEN = 240  # px: kesim şeridinde bir karenin genişliği
KESIM_SATIR = 4  # satır başına kesim (önce + sonra = 8 kare)


def kesim_anlari(plan: dict, seans: Path) -> list[float]:
    """Son derleme videosunda parçadan parçaya geçiş anları (sn; giriş dahil zaman çizgisi)."""
    import tools.kurgu as kurgu
    from tools.marka_video import GIRIS_SN
    from tools.yayin import _sure
    t = GIRIS_SN if plan.get("giris", kurgu.MARKA_VARSAYILAN) else 0.0
    out = []
    for i, p in enumerate(kurgu.derleme_parcalari(plan, seans)):
        if i:
            out.append(round(t, 3))
        t += _sure(p)
    return out


def kesim_seridi(seans: Path, video: Path) -> Path:
    """Her kesimin hemen önceki ve sonraki karesi yan yana, altında zamanı: `2 - Seçim/kesimler.jpg`. Videonun
    tamamını izlemeden geçişleri (sıçrama, yarım kalan hareket, menü) gözden geçirmek için."""
    import subprocess
    import tempfile
    from PIL import Image, ImageDraw
    from tools.ortak import FF, incele
    seans, video = Path(seans), Path(video)
    anlar = kesim_anlari(json_oku(seans / "kurgu.json"), seans)
    if not anlar:
        raise ValueError("derlemede kesim yok")
    kare = 1 / (incele(video).fps or 60)
    yuk = round(KESIM_KARE_GEN * 9 / 16)
    ic, ara, etiket = 2, 12, 18
    cift = 2 * KESIM_KARE_GEN + ic
    sutun = min(len(anlar), KESIM_SATIR)
    satir = -(-len(anlar) // KESIM_SATIR)
    tuval = Image.new("RGB", (sutun * cift + (sutun - 1) * ara, satir * (yuk + etiket + ara) - ara), (20, 20, 20))
    ciz = ImageDraw.Draw(tuval)
    with tempfile.TemporaryDirectory() as g:
        for n, c in enumerate(anlar):
            x0, y0 = (n % KESIM_SATIR) * (cift + ara), (n // KESIM_SATIR) * (yuk + etiket + ara)
            for j, zaman in enumerate((max(c - 1.5 * kare, 0.0), c + 0.5 * kare)):
                jpg = Path(g) / f"{n}_{j}.jpg"
                subprocess.run([FF, "-v", "error", "-y", "-ss", f"{zaman:.4f}", "-i", str(video), "-frames:v", "1",
                                "-vf", f"scale={KESIM_KARE_GEN}:{yuk}", str(jpg)], check=True)
                tuval.paste(Image.open(jpg), (x0 + j * (KESIM_KARE_GEN + ic), y0))
            ciz.text((x0 + 2, y0 + yuk + 2), f"{n + 1}. kesim {_dk(c)}", fill=(230, 230, 230))
    yol = Y.secim(seans) / "kesimler.jpg"
    yol.parent.mkdir(parents=True, exist_ok=True)
    tuval.save(yol, quality=85)
    return yol


def kisa_ad(video: str) -> str:
    """`… 20.17.37.02.mp4` → `02`; noktasız adda kendisi."""
    return Path(video).stem.rsplit(".", 1)[-1]


def _dk(sn: float) -> str:
    s = int(round(sn))
    return f"{s // 60:02d}:{s % 60:02d}"


def _konusma_md(paragraflar: list[Paragraf], yedek: list[str]) -> str:
    s = ["# Konuşma paragrafları", "",
         "Claude bunları konu değişince bölümlere ayırır ve `onizleme/bolumler.json` yazar.", ""]
    if yedek:
        s += ["Az konuşulan kayıtlar (eski aday listesinde, `adaylar.md`): " + ", ".join(yedek), ""]
    for p in paragraflar:
        s.append(f"### [{p.no}] {kisa_ad(p.video)} · {_dk(p.bas)}–{_dk(p.son)}")
        s += [f"{e}: {m}" for e, m in p.satirlar]
        s.append("")
    return "\n".join(s)


def hazirla_bolumler(seans: Path) -> dict:
    """Kayıtları sırayla paragraflara böler; `onizleme/paragraflar.json`, `nefes.json`, `konusma.md` yazar.
    Konuşma yoğunluğu YOGUNLUK_ESIK altındaki kayıtlar için eski aday listesi üretilir; seans
    cevabı (tools.tercih `gece`) sohbet ya da sürüş ise yoğunluğa bakılmaz."""
    from tools.adaylar import adaylari_bul, onizleme_uret
    from tools.kanal import kanal
    from tools.tercih import oku as tercih_oku
    seans = Path(seans)
    a = Y.arac(seans)
    gece = tercih_oku(seans)["gece"]
    paragraflar: list[Paragraf] = []
    nefesler: list[dict] = []
    yedek: list[str] = []
    for v in videolar(Y.kayitlar(seans)):
        oz = json_oku(a / f"{v.stem}.ozellik.json")
        sure = len(oz["loud"]) * oz["adim"]
        arac_yol = a / f"{v.stem}.arac.json"
        arac = json_oku(arac_yol)["guven"] if arac_yol.exists() else []
        kel: list[Kelime] = []
        izler = []
        for iz in (0, 1):
            p = a / f"{v.stem}.iz{iz}.kelimeler.json"
            if p.exists():
                izler.append(iz)
                kel += [Kelime(**d) for d in json_oku(p)]
        if gece == "surus" or (gece == "karisik" and konusma_yogunlugu(kel, sure) < YOGUNLUK_ESIK):
            yedek.append(v.name)
            continue
        mik = kanal().mikrofon_izi
        paragraflar += paragraflar_cikar(kel, v.name, len(paragraflar) + 1, mik if mik in izler else None)
        nefesler += nefes_adaylari(kel, oz, arac, v.name, sure)
    o = Y.secim(seans)
    json_yaz(o / "paragraflar.json", paragraflar)
    json_yaz(o / "nefes.json", nefesler)
    (o / "konusma.md").write_text(_konusma_md(paragraflar, yedek), encoding="utf-8")
    if yedek:
        onizleme_uret(seans, adaylari_bul(seans, sadece=set(yedek)))
    return {"paragraf": len(paragraflar), "yedek": yedek}


if __name__ == "__main__":
    kullanim = ("Kullanım: python -m tools.bolumler hazirla|onizle <seans> | "
                "derleme <seans> <no> [<no> …] [--sessiz-kalsin] | kesimler <seans>")
    if len(sys.argv) < 3 or sys.argv[1] not in ("hazirla", "onizle", "derleme", "kesimler"):
        sys.exit(kullanim)
    s = Path(sys.argv[2])
    try:
        if sys.argv[1] == "hazirla":
            print(hazirla_bolumler(s))
        elif sys.argv[1] == "onizle":
            print(bolum_onizleme_uret(s))
        elif sys.argv[1] == "kesimler":
            from tools.kurgu import _dosya_adi
            plan = json_oku(s / "kurgu.json")
            print(kesim_seridi(s, Y.uzun(s) / f"{_dosya_adi(plan['baslik'])}.mp4"))
        else:
            nolar = [x for x in sys.argv[3:] if x != "--sessiz-kalsin"]
            if not nolar or not all(x.isdigit() for x in nolar):
                sys.exit(kullanim)
            print(derleme_yaz(s, [int(x) for x in nolar], "--sessiz-kalsin" not in sys.argv))
    except BolumHatasi as e:
        sys.exit(f"bolumler.json hatalı: {e}")
