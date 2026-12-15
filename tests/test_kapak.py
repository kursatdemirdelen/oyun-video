import numpy as np
import pytest
from PIL import Image

from tools.kapak import (BOYUT, GUVENLI, SADE_STILLER, arka_plan, foto_kapak, kanal_kapagi,
                         kapak_ciz, kontrol_ciz, sade_kapak)
from tools.marka import amblem, filigran, profil_resmi, serit_renkleri


def _icinde(kutu, alan):
    return kutu[0] >= alan[0] and kutu[1] >= alan[1] and kutu[2] <= alan[2] and kutu[3] <= alan[3]


def test_guvenli_alan_ortada():
    x0, y0, x1, y1 = GUVENLI
    assert (x1 - x0, y1 - y0) == (1546, 423)
    assert x0 == 2560 - x1 and abs(y0 - (1440 - y1)) <= 1  # 1440-423 tek sayı


def test_arka_plan_ust_alt_seridi_kirpar_ve_kaplar():
    kare = Image.new("RGB", (2560, 1440), (0, 200, 0))
    kare.paste((255, 0, 0), (0, 0, 2560, 44))
    kare.paste((0, 0, 255), (0, 1396, 2560, 1440))
    a = arka_plan(kare, kirp=44)
    assert a.size == BOYUT
    r, g, b = a.getpixel((1280, 0))
    assert g > 150 and r < 60
    r, g, b = a.getpixel((1280, 1439))
    assert g > 150 and b < 60


def test_arka_plan_kutuyu_kaplar():
    kare = Image.new("RGB", (2560, 1440), (0, 0, 0))
    kare.paste((255, 255, 255), (1000, 600, 1640, 960))  # 640x360 beyaz kutu
    a = arka_plan(kare, kirp=44, kutu=(1000, 600, 640))
    assert a.size == BOYUT
    assert min(a.getpixel((40, 40))) > 200 and min(a.getpixel((2520, 1400))) > 200


def test_arka_plan_kutu_kareden_tasarsa_iceri_kaydirilir():
    kare = Image.new("RGB", (2560, 1440), (0, 200, 0))
    kare.paste((255, 0, 0), (0, 0, 2560, 44))
    a = arka_plan(kare, kirp=44, kutu=(-300, -300, 1280))
    assert a.size == BOYUT and a.getpixel((0, 0))[0] < 60  # kırpılan şerit geri gelmez


def test_yazi_saga_hizali():
    arka = Image.new("RGB", BOYUT, (180, 180, 180))
    _, kutu = kapak_ciz(arka, "Sürat DD", "DRIFT & DRIVE", "Arkadaşlarla drift", hiza="sag")
    _, orta = kapak_ciz(arka, "Sürat DD", "DRIFT & DRIVE", "Arkadaşlarla drift")
    assert GUVENLI[2] - 40 <= kutu[2] <= GUVENLI[2] and kutu[0] > orta[0] + 200


def test_yazi_guvenli_alanda_ve_arka_plan_gorunur():
    arka = Image.new("RGB", BOYUT, (180, 180, 180))
    im, kutu = kapak_ciz(arka, "Sürat DD", "DRIFT & DRIVE", "Arkadaşlarla drift ve sürüş simülasyonları")
    assert im.size == BOYUT and im.mode == "RGB"
    assert _icinde(kutu, GUVENLI)
    assert kutu[2] - kutu[0] > 1546 * 0.5  # ad güvenli alanı dolduracak kadar büyük
    assert max(im.getpixel((20, 20))) > 40  # karartma kareyi siyaha boğmuyor


def test_uzun_slogan_kuculur_ve_tasmaz():
    arka = Image.new("RGB", BOYUT, (90, 90, 90))
    _, kutu = kapak_ciz(arka, "Sürat DD", "DRIFT & DRIVE", "Çok " * 40)
    assert _icinde(kutu, GUVENLI)


def test_slogansiz_iki_satir_ortada():
    arka = Image.new("RGB", BOYUT, (180, 180, 180))
    _, ikili = kapak_ciz(arka, "Sürat DD", "DRIFT & DRIVE", "")
    _, uclu = kapak_ciz(arka, "Sürat DD", "DRIFT & DRIVE", "Arkadaşlarla drift")
    assert _icinde(ikili, GUVENLI)
    assert ikili[3] - ikili[1] < uclu[3] - uclu[1] - 60       # üçüncü satır ve boşluğu yok
    assert abs((ikili[1] + ikili[3]) / 2 - 720) <= 8           # blok dikeyde ortalı (boş satıra pay yok)


def test_sade_stiller_tanimli():
    assert set(SADE_STILLER) == {"orta", "serit", "cizgi", "marka"}


@pytest.mark.parametrize("stil", ["orta", "serit", "cizgi", "marka"])
def test_sade_kapak_icerigi_guvenli_alanda(stil):
    im, kutu = sade_kapak(stil, "ORNEK KANAL")  # ad uzunluğu genişliği belirler
    assert im.size == BOYUT and im.mode == "RGB"
    assert kutu is not None and _icinde(kutu, GUVENLI)
    assert kutu[2] - kutu[0] > 1546 * 0.4  # ad küçük kalmıyor


def test_sade_kapak_bilinmeyen_stil():
    with pytest.raises(ValueError, match="stil"):
        sade_kapak("yok")


def test_serit_stili_kapagi_boydan_keser():
    im, _ = sade_kapak("serit")
    a = np.asarray(im).astype(int)
    kirmizi = (abs(a[..., 0] - serit_renkleri()[2][0]) < 30) & (a[..., 1] < 40) & (a[..., 2] < 60)
    assert kirmizi[5].any() and kirmizi[-5].any()  # üst ve alt kenarda M kırmızısı


def test_amblem_seffaf_kenarli_ve_renkli():
    im = amblem(300)
    assert im.size == (300, 300) and im.mode == "RGBA"
    assert im.getpixel((0, 0))[3] == 0 and im.getpixel((299, 299))[3] == 0
    a = np.asarray(im)
    for r in serit_renkleri():  # üç M rengi de amblemde var
        assert (np.abs(a[..., :3].astype(int) - r).max(-1) < 12).any()


def test_amblem_beyaz_kare_plaka():
    """Köşeleri yuvarlak beyaz kare plaka: kenar ortaları dolu ve açık renkli, plaka çoğunlukla beyaz."""
    a = np.asarray(amblem(300)).astype(int)
    for x, y in ((150, 2), (150, 297), (2, 150), (297, 150)):
        assert a[y, x, 3] == 255 and a[y, x, :3].min() > 230
    beyaz = (a[..., 3] > 200) & (a[..., :3].min(-1) > 230)
    assert beyaz.mean() > 0.6


def test_amblem_koyu_yazi_plakada_ortali():
    """Logo, M çubuğu ve kanal adı bloğu plakanın ortasında: dört kenarda boşluk dengeli."""
    a = np.asarray(amblem(300)).astype(int)
    koyu = (a[..., 3] > 200) & (a[..., :3].max(-1) < 90)
    yy, xx = np.nonzero(koyu)
    assert abs((xx.min() + xx.max()) / 2 - 149.5) <= 9
    assert abs((yy.min() + yy.max()) / 2 - 149.5) <= 9
    assert 0.45 <= (xx.max() - xx.min()) / 300 <= 0.7  # DD plakayı ezmiyor, küçük de kalmıyor


def test_filigran_150_seffaf_ve_dolu():
    """YouTube marka filigranı: 150x150 şeffaf PNG; amblem kareyi yatayda doldurur, köşeler boş."""
    im = filigran()
    assert im.size == (150, 150) and im.mode == "RGBA"
    alfa = im.getchannel("A")
    assert alfa.getpixel((0, 0)) == 0 and alfa.getpixel((149, 149)) == 0
    x0, y0, x1, y1 = alfa.getbbox()
    assert x1 - x0 >= 130  # küçük kalmıyor
    assert (np.asarray(alfa) > 200).mean() > 0.12  # ince çizgilerden ibaret değil, okunur


def test_profil_amblemi_daire_kirpmasinda_kesilmez():
    """YouTube profil resmini daire içinde gösterir: daire dışında plakadan (açık renk) piksel kalmaz."""
    im = profil_resmi(800)
    assert im.size == (800, 800) and im.mode == "RGB"
    a = np.asarray(im).astype(int)
    yy, xx = np.mgrid[:800, :800]
    disari = (xx - 399.5) ** 2 + (yy - 399.5) ** 2 > 392 ** 2
    assert a[disari].max() < 60
    assert (a[200:600, 200:600].min(-1) > 230).mean() > 0.4  # ortada beyaz plaka


def test_kanal_kapagi_icerigi_guvenli_alanda():
    im, kutu = kanal_kapagi()
    assert im.size == BOYUT and im.mode == "RGB"
    assert kutu is not None and _icinde(kutu, GUVENLI)
    assert kutu[2] - kutu[0] > 1546 * 0.6
    assert abs((kutu[1] + kutu[3]) / 2 - 720) <= 12  # blok dikeyde ortalı


def test_kanal_kapagi_solda_logo_sagda_ad():
    im, kutu = kanal_kapagi()
    a = np.asarray(im).astype(int)
    sol = a[kutu[1]:kutu[3], kutu[0]:kutu[0] + 200]
    assert (sol.min(-1) > 230).mean() > 0.3  # beyaz plaka solda
    for r in serit_renkleri():
        assert (np.abs(sol - r).max(-1) < 30).any()
    sag = a[kutu[1]:kutu[3], kutu[0] + 400:kutu[2]]
    assert (sag.min(-1) > 230).any()  # açık renk ad yazısı sağda
    assert a[60, 60].max() < 70  # zemin koyu


def _sahte_foto():
    """Gri zeminde kırmızı 'araba' (kutu: 0.3-0.7 x, 0.4-0.8 y)."""
    im = Image.new("RGB", (1920, 1080), (120, 120, 120))
    im.paste((230, 20, 20), (576, 432, 1344, 864))
    return im, (0.3, 0.4, 0.7, 0.8)


def test_foto_kapak_sag_duzen_araba_sagda_yazi_solda():
    foto, araba = _sahte_foto()
    im, kutu = foto_kapak(foto, araba, "sag")
    assert im.size == BOYUT and im.mode == "RGB"
    assert _icinde(kutu, GUVENLI) and kutu[2] < 1600
    r, g, b = im.getpixel((1880, 730))
    assert r > g + 60  # araba sağda görünür
    assert max(im.getpixel((300, 720))) < 70  # sol taraf koyu


def test_foto_kapak_tam_duzen_yazi_ortada_foto_kaplar():
    foto, araba = _sahte_foto()
    im, kutu = foto_kapak(foto, araba, "tam")
    assert _icinde(kutu, GUVENLI)
    assert abs((kutu[0] + kutu[2]) / 2 - 1280) <= 12 and abs((kutu[1] + kutu[3]) / 2 - 720) <= 12
    assert max(im.getpixel((2300, 400))) > 15  # fotoğraf kenara kadar
    a = np.asarray(im).astype(int)
    assert (a[1000:1100, 1000:1560, 0] - a[1000:1100, 1000:1560, 1]).mean() > 15  # araba ortada (solgun kırmızı)


def test_foto_kapak_bilinmeyen_duzen():
    foto, araba = _sahte_foto()
    with pytest.raises(ValueError, match="duzen"):
        foto_kapak(foto, araba, "yok")


def test_kontrol_cizgileri():
    im = kontrol_ciz(Image.new("RGB", BOYUT, (0, 0, 0)))
    assert im.size == BOYUT
    assert im.getpixel((GUVENLI[0], 1280 // 2 + 300 // 2)) != (0, 0, 0)  # güvenli alan sol kenarı çizili


def test_renkler_kanaldan(kanal_degistir):
    from tools.marka import vurgu_rengi
    assert serit_renkleri() == [(0, 157, 224), (30, 52, 128), (226, 0, 26)] and vurgu_rengi() == (255, 196, 0)
    kanal_degistir(renkler={"serit": ["#ff0000", "#00ff00", "#0000ff"], "vurgu": "#00ffff"})
    assert serit_renkleri() == [(255, 0, 0), (0, 255, 0), (0, 0, 255)] and vurgu_rengi() == (0, 255, 255)


def test_amblem_kanal_logosuyla_degisir(kanal_degistir):
    once = np.asarray(amblem(200))
    kanal_degistir(logo="OT", ad="ORNEK TV")
    assert not np.array_equal(once, np.asarray(amblem(200)))
