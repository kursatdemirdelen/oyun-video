"""tools.efekt: efekt modeli, dağıtma, tekrar bulma, ses/zoom/görsel filtreleri."""
import json
import subprocess

import pytest
from PIL import Image

from tools import efekt
from tools import efekt_gorsel as m_gorsel
from tools import efekt_ses as m_ses
from tools.ortak import FF, Kelime
from tools import yollar as Y


def _katalog(kanal_klasoru, sesler):
    k = kanal_klasoru / "malzeme" / "ses"
    k.mkdir(exist_ok=True)
    (k / "katalog.json").write_text(json.dumps({"hedef_lufs": -16, "sesler": sesler}), encoding="utf-8")
    return k


def _ses_dosyasi(yol, sure=2.0):
    yol.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=600:d={sure}", "-ac", "2", str(yol)],
                   check=True)
    return yol


def _p(video="a.mp4", bas=10.0, sure=5.0, **ek):
    return {"video": video, "bas": bas, "sure": sure, **ek}


def test_tekrar_bul_ardisik_soyleyis():
    kel = [Kelime("hop", 1.0, 1.2, 0), Kelime("hop", 1.5, 1.7, 0), Kelime("lan", 1.8, 2.0, 0), Kelime("hop!", 2.3, 2.5, 0),
           Kelime("hop", 9.0, 9.2, 0)]
    d = efekt.tekrar_bul(kel)
    assert d == [{"kelime": "hop", "anlar": [1.0, 1.5, 2.3]}]


def test_tekrar_bul_aralik_ve_en_az():
    kel = [Kelime("bekle", 0.0, 0.3, 0), Kelime("bekle", 2.0, 2.3, 0), Kelime("bekle", 4.0, 4.3, 0)]
    assert efekt.tekrar_bul(kel) == []  # aralık 1,6 sn'den uzun
    kel = [Kelime("hayır", 0.0, 0.3, 0), Kelime("hayır", 0.5, 0.8, 0)]
    assert efekt.tekrar_bul(kel) == []  # 2 kez yetmez


def test_dagit_parca_icine_dusen_efekt():
    efektler = [{"video": "a.mp4", "zaman": 12.0, "tur": "zoom"},
                {"video": "a.mp4", "zaman": 30.0, "tur": "zoom"},
                {"video": "b.mp4", "zaman": 12.0, "tur": "zoom"},
                {"video": "a.mp4", "zaman": 11.0, "tur": "zoom", "yalniz": "shorts"}]
    out = efekt.dagit([_p(), _p(bas=28.0)], efektler, "derleme")
    assert [e["t"] for e in out[0]["efekt"]] == [2.0]
    assert [e["t"] for e in out[1]["efekt"]] == [2.0]
    out = efekt.dagit([_p()], efektler, "shorts")
    assert sorted(e["t"] for e in out[0]["efekt"]) == [1.0, 2.0]


def test_dagit_agir_cekim_ve_kapat():
    out = efekt.dagit([_p(yavas=True)], [{"video": "a.mp4", "zaman": 12.0, "tur": "zoom"}], "derleme")
    assert out[0]["efekt"][0]["t"] == 4.0
    out = efekt.dagit([_p()], [{"video": "a.mp4", "zaman": 12.0, "tur": "ses", "ses": "x", "kapat": True}],
                      "derleme")
    assert out[0]["efekt"][0]["t"] == pytest.approx(2.0 - efekt.KAPAT_ONCE)


def test_dagit_efektsiz_parcayi_degistirmez():
    p = _p()
    assert efekt.dagit([p], [], "derleme")[0] is p
    assert efekt.dagit([p], [{"video": "a.mp4", "zaman": 99.0, "tur": "zoom"}], "derleme")[0] is p


def test_dagit_tekrar_anlari():
    e = {"video": "a.mp4", "zaman": 11.0, "tur": "tekrar", "kelime": "hop", "anlar": [11.0, 11.5, 12.0, 40.0]}
    out = efekt.dagit([_p()], [e], "shorts")
    assert out[0]["efekt"][0]["anlar"] == [1.0, 1.5, 2.0]


def test_zoom_merkezi():
    f, _ = m_gorsel.zoom_filtresi([{"tur": "zoom", "t": 1.0, "merkez": [0.3, 0.4]}], 5.0, "[s]", (1080, 1920))
    assert "if(between(in_time,1.000,1.800),iw*0.300,iw/2)" in f and "ih*0.400" in f
    f, _ = m_gorsel.zoom_filtresi([{"tur": "zoom", "t": 1.0}], 5.0, "[s]", (1080, 1920))
    assert "between" not in f


def test_zoom_ifadesi():
    assert m_gorsel.zoom_ifadesi([{"tur": "ses", "t": 1.0}], 5.0) is None
    z = m_gorsel.zoom_ifadesi([{"tur": "zoom", "t": 1.0, "oran": 1.3, "sure": 0.5}], 5.0)
    assert z.startswith("1+") and "0.300" in z and "1.500" in z


def test_dogrula_hatalari(kanal_klasoru, tmp_path):
    seans = tmp_path / "s"
    (seans / Y.KAYIT).mkdir(parents=True)
    (seans / Y.KAYIT / "a.mp4").write_bytes(b"")
    with pytest.raises(efekt.EfektHatasi, match="tur"):
        efekt.efektleri_dogrula([{"video": "a.mp4", "zaman": 1, "tur": "patlama"}], seans)
    with pytest.raises(efekt.EfektHatasi, match="kayıt yok"):
        efekt.efektleri_dogrula([{"video": "b.mp4", "zaman": 1, "tur": "zoom"}], seans)
    with pytest.raises(efekt.EfektHatasi, match="katalogda yok"):
        efekt.efektleri_dogrula([{"video": "a.mp4", "zaman": 1, "tur": "ses", "ses": "yok"}], seans)
    with pytest.raises(efekt.EfektHatasi, match="görsel yok"):
        efekt.efektleri_dogrula([{"video": "a.mp4", "zaman": 1, "tur": "gorsel", "dosya": "x.png"}], seans)
    Image.new("RGB", (40, 30)).save(kanal_klasoru / "malzeme" / "mim" / "x.png")
    with pytest.raises(efekt.EfektHatasi, match="konum"):
        efekt.efektleri_dogrula([{"video": "a.mp4", "zaman": 1, "tur": "gorsel", "dosya": "x.png",
                                  "konum": "orta"}], seans)
    efekt.efektleri_dogrula([{"video": "a.mp4", "zaman": 1, "tur": "gorsel", "dosya": "x.png", "konum": "tam",
                              "giris": "kay"}], seans)


def test_ses_bilgisi_katalogdan(kanal_klasoru):
    _katalog(kanal_klasoru, {"hihi": {"dosya": "h.wav", "tur": "mim", "lufs": -20, "bas": 0.5, "sure": 1.2},
                             "trap": {"dosya": "t.wav", "tur": "kisa_muzik", "lufs": -10, "sure": 4}})
    b = efekt.ses_bilgisi({"ses": "hihi"})
    assert (b["bas"], b["sure"], b["kazanc"], b["fon"]) == (0.5, 1.2, 4.0, 0.75)
    b = efekt.ses_bilgisi({"ses": "trap", "sure": 2.5, "seviye": -4})
    assert (b["sure"], b["kazanc"], b["fon"], b["konusma"]) == (2.5, -10.0, 1.0, 0.0)


def test_uyarilar_art_arda_ayni_ses():
    e = [{"video": "a", "zaman": 1, "tur": "ses", "ses": "x"}, {"video": "a", "zaman": 9, "tur": "ses", "ses": "x"},
         {"video": "a", "zaman": 20, "tur": "ses", "ses": "y"}]
    u = efekt.efekt_uyarilari(e, "derleme")
    assert any("art arda" in x for x in u) and any("bir dakikada 3" in x for x in u)
    assert efekt.efekt_uyarilari(e[2:], "derleme") == []


def test_kapat_araliklari():
    kel = [Kelime("siktir", 5.0, 5.4, 0), Kelime("lan", 6.0, 6.2, 0)]
    e = [{"tur": "ses", "kapat": True, "t": 5.0 - 3.0 - efekt.KAPAT_ONCE}]
    assert efekt.kapat_araliklari(e, kel, 3.0) == [(5.0, 5.4)]


def test_fon_araliklari(kanal_klasoru):
    _katalog(kanal_klasoru, {"trap": {"dosya": "t.wav", "tur": "kisa_muzik", "lufs": -10, "sure": 3},
                             "vur": {"dosya": "v.wav", "tur": "vurgu", "lufs": -10, "sure": 1}})
    p = [{**_p(sure=5.0), "efekt": [{"tur": "ses", "ses": "vur", "t": 0.5}]},
         {**_p(sure=4.0), "efekt": [{"tur": "ses", "ses": "trap", "t": 1.0}]}]
    assert m_ses.fon_araliklari(p) == [(6.0, 9.0, 1.0)]  # trap 3 sn ama parça 4-1 = 3 sn kalıyor


def test_tekrar_yerlesimi_buyur():
    y = m_gorsel._tekrar_yerlesim(4, (1080, 1920), True)
    assert [p for _, _, p, _ in y] == sorted(p for _, _, p, _ in y)
    assert all(1920 * 0.36 < cy < 1920 * 0.62 for _, cy, _, _ in y)  # altyazının altında


def test_merkez_dikey_altyazi_ustu():
    for konum in efekt.KONUMLAR:
        x, y = m_gorsel._merkez(konum, 300, 200, (1080, 1920), True)
        assert 0 < x < 1080 and 1920 * 0.36 - 1 <= y - 100 and y + 100 <= 1920 * 0.62 + 1


@pytest.mark.yavas
def test_ses_efekti_karisir(kanal_klasoru, tmp_path):
    k = _katalog(kanal_klasoru, {"bip": {"dosya": "b.wav", "tur": "vurgu", "lufs": -16, "sure": 0.5}})
    _ses_dosyasi(k / "b.wav", 1.0)
    sesler = m_ses.ses_efektleri([{"tur": "ses", "ses": "bip", "t": 1.0}], 3.0)
    girdi, f = m_ses.ses_filtresi(sesler, "[0:a]", 1, "[o]")
    out = tmp_path / "o.wav"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-t", "3", "-i", "anullsrc=r=48000:cl=stereo",
                    *map(str, girdi), "-filter_complex", ";".join(f), "-map", "[o]", str(out)], check=True)
    r = subprocess.run([FF, "-i", str(out), "-af", "astats=metadata=1:reset=0", "-f", "null", "-"],
                       capture_output=True, text=True)
    assert "RMS level dB: -inf" not in r.stderr.split("Overall")[-1]


@pytest.mark.yavas
def test_gorsel_katmani_ciziliyor(kanal_klasoru, tmp_path):
    Image.new("RGB", (400, 300), (255, 0, 0)).save(kanal_klasoru / "malzeme" / "mim" / "k.png")
    kat = m_gorsel.katman_ogeleri([{"tur": "gorsel", "dosya": "k.png", "konum": "sag_alt", "giris": "kay", "t": 0.5,
                                 "sure": 1.0}], 2.0, (640, 360), False, tmp_path, "p0")
    girdi, f, son = m_gorsel.katman_filtresi(kat, "[0:v]", 1, (640, 360), 2.0)
    out = tmp_path / "v.png"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=640x360:r=60:d=2",
                    *map(str, girdi), "-filter_complex", ";".join(f) + f";{son}null[v]", "-map", "[v]",
                    "-ss", "1.2", "-frames:v", "1", str(out)], check=True)
    img = Image.open(out).convert("RGB")
    x = kat[0]["x"] + kat[0]["w"] // 2
    y = kat[0]["y"] + kat[0]["h"] // 2
    assert img.getpixel((x, y))[0] > 200


@pytest.mark.yavas
@pytest.mark.parametrize("dikey", [False, True])
def test_kurgu_efektli_short_uretir(kanal_klasoru, tmp_path, ornek_video, dikey):
    """Uçtan uca: zoom + görsel + tekrar + ses efekti olan plan üretilir; süre ve görsel doğru."""
    from tools import kurgu
    from tools.ortak import incele, json_yaz
    s = tmp_path / "seans"
    for alt in (Y.KAYIT, Y.ARAC, Y.SECIM):
        (s / alt).mkdir(parents=True)
    ornek_video(sure=6, ad="a.mp4", klasor=s / Y.KAYIT, boyut="640x360")
    json_yaz(s / Y.ARAC / "a.iz0.kelimeler.json",
             [{"metin": "hop", "bas": b, "son": b + 0.2, "iz": 0} for b in (2.0, 2.4, 2.8)])
    Image.new("RGB", (300, 200), (255, 0, 0)).save(kanal_klasoru / "malzeme" / "mim" / "k.png")
    k = _katalog(kanal_klasoru, {"bip": {"dosya": "b.wav", "tur": "kisa_muzik", "lufs": -16, "sure": 1.0}})
    _ses_dosyasi(k / "b.wav", 1.5)
    efektler = [{"video": "a.mp4", "zaman": 1.2, "tur": "zoom"},
                {"video": "a.mp4", "zaman": 1.5, "tur": "gorsel", "dosya": "k.png", "konum": "tam", "sure": 1.0},
                {"video": "a.mp4", "zaman": 2.0, "tur": "tekrar", "kelime": "hop"},
                {"video": "a.mp4", "zaman": 3.5, "tur": "ses", "ses": "bip"}]
    plan = {"baslik": "T", "derleme": [], "efektler": efektler, "giris": False, "bitis": False,
            "shorts": [{"ad": "x", "parcalar": [{"video": "a.mp4", "bas": 1.0, "sure": 4.0}]}]}
    if not dikey:
        plan = {**plan, "derleme": plan["shorts"][0]["parcalar"], "shorts": []}
    json_yaz(s / "kurgu.json", plan)
    out = kurgu.uret(s, sansursuz=True, onizleme=not dikey, taslak=dikey)
    assert len(out) == 1 and abs(incele(out[0]).sure - 4.0) < 0.15
    kare = tmp_path / "k.png"
    subprocess.run([FF, "-v", "error", "-y", "-ss", "1.2", "-i", str(out[0]), "-frames:v", "1", str(kare)], check=True)
    img = Image.open(kare).convert("RGB")
    r, g, b = img.getpixel((img.width // 2, int(img.height * (0.49 if dikey else 0.5))))
    assert r > 180 and g < 90 and b < 90  # tam ekran kırmızı görsel ortada


def test_parca_muzigi_fonu_susturur(kanal_klasoru):
    _ses_dosyasi(kanal_klasoru / "malzeme" / "muzik" / "phonk.wav", 3.0)
    out = efekt.dagit([_p(sure=4.0, muzik={"dosya": "phonk.wav", "bas": 0.5}), _p(bas=20.0)], [], "derleme")
    m = out[0]["efekt"][0]
    assert (m["muzik"], m["bas"], m["sure"], m["t"]) == ("phonk.wav", 0.5, 4.0, 0.0)
    assert "efekt" not in out[1]
    b = efekt.ses_bilgisi(m)
    assert b["fon"] == 1.0 and b["tur"] == "kisa_muzik"
    assert m_ses.fon_araliklari(out) == [(0.0, 4.0, 1.0)]


@pytest.mark.yavas
def test_resolve_gorselleri_sabit_kare(kanal_klasoru, tmp_path):
    Image.new("RGB", (400, 300), (255, 0, 0)).save(kanal_klasoru / "malzeme" / "mim" / "k.png")
    p = [{**_p(sure=4.0), "efekt": [{"tur": "gorsel", "dosya": "k.png", "konum": "tam", "t": 1.0, "sure": 1.5},
                                    {"tur": "tekrar", "kelime": "hop", "t": 2.0, "anlar": [2.0, 2.4, 2.8]}]}]
    out = m_gorsel.resolve_gorselleri(p, (640, 360), 3.0, tmp_path / "g")
    assert len(out) == 4 and out[0]["zaman"] == 4.0 and out[0]["iz"] == 3
    assert all(Image.open(o["dosya"]).size == (640, 360) for o in out)


def test_turkce_buyuk_ve_sigdir_bandi():
    assert m_gorsel.tr_buyuk("çinli ılık") == "ÇİNLİ ILIK"
    bant = (0.30, 0.60)
    for konum in efekt.KONUMLAR:
        if konum == "tam":
            continue
        w, h = m_gorsel._kutu(konum, (1080, 1920), True, bant)
        x, y = m_gorsel._merkez(konum, w, h, (1080, 1920), True, bant)
        assert 1920 * 0.30 - 1 <= y - h / 2 and y + h / 2 <= 1920 * 0.60 + 1


def test_yay_olcek_tasip_yerine_oturur():
    olcekler = [m_gorsel._yay_olcek(i / 60) for i in range(60)]
    assert olcekler[0] < 0.1
    assert 1.05 < max(olcekler) <= m_gorsel.YAY_TEPE  # taşar ama kutudan çıkmaz
    assert m_gorsel._yay_olcek(m_gorsel.YAY_SN) == 1.0


def test_yay_girisli_sprite_kutusu_tasmaya_yer_birakir(tmp_path):
    img = Image.new("RGBA", (100, 80), (255, 0, 0, 255))
    mov, kw, kh = m_gorsel.sprite_uret(img, 1.0, "yay", tmp_path / "y.mov")
    assert mov.exists() and kw >= 100 * m_gorsel.YAY_TEPE and kh >= 80 * m_gorsel.YAY_TEPE


def test_donma_parcayi_boler():
    e = [{"video": "a.mp4", "zaman": 12.0, "tur": "donma", "kelime": "kitap gibi"},
         {"video": "a.mp4", "zaman": 40.0, "tur": "donma", "kelime": "yok", "yalniz": "shorts"}]
    p = [_p("a.mp4", 10.0, 5.0, mim="m.mp4", gecis="bulanik"), _p("b.mp4", 0, 3)]
    out = efekt.donma_bol(p, e, "derleme")
    assert [(x["bas"], x["sure"]) for x in out] == [(10.0, 2.0), (12.0, 3.0), (0, 3)]
    assert out[0]["donma"] == {"kelime": "kitap gibi", "sure": efekt.DONMA_SN}
    assert not out[0].get("mim") and not out[0].get("gecis")  # mim ve geçiş bölünen parçanın sonunda kalır
    assert out[1]["mim"] == "m.mp4" and out[1]["gecis"] == "bulanik" and "donma" not in out[1]
    assert efekt.donma_bol(p, e[1:], "derleme") == p  # yalnız shorts için olan donma derlemeye girmez
    assert efekt.donma_bol([_p("a.mp4", 10.0, 5.0, yavas=True)], e, "derleme")[0]["sure"] == 5.0  # ağır çekimde yok


def test_donma_dogrulama(kanal_klasoru, tmp_path):
    seans = tmp_path / "s"
    (Y.kayitlar(seans)).mkdir(parents=True)
    (Y.kayitlar(seans) / "a.mp4").write_bytes(b"x")
    efekt.efektleri_dogrula([{"video": "a.mp4", "zaman": 1, "tur": "donma", "kelime": "hop"}], seans)
    with pytest.raises(efekt.EfektHatasi, match="donma"):
        efekt.efektleri_dogrula([{"video": "a.mp4", "zaman": 1, "tur": "donma", "sure": 5}], seans)
