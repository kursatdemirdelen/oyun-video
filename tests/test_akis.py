import pytest

from tools import akis, tercih
from tools.ortak import json_oku
from tools import yollar as Y


class _Surec:
    """Arkadaki analiz süreci yerine: başlangıcı ve beklenmesi kaydedilir."""
    returncode = 0

    def __init__(self, cagri, ad):
        self.cagri, self.ad, self.bitti, self.olduruldu = cagri, ad, False, False
        cagri.append(("analiz başladı", ad))

    def communicate(self):
        self.bitti = True
        self.cagri.append(("analiz", self.ad))
        return None, "analiz patladı"

    def poll(self):
        return self.returncode if self.bitti else None

    def kill(self):
        self.olduruldu = True


@pytest.fixture
def sahte(monkeypatch, tmp_path):
    cagri = []

    def seans_olustur(ad, kaynak, steam=None, kok=None, **_):
        s = tmp_path / "seanslar" / f"2026-12-09_{ad}"
        (s / Y.KAYIT).mkdir(parents=True)
        cagri.append(("seans", ad))
        return s

    def adim(ad):
        return lambda s: cagri.append((ad, s.name))

    monkeypatch.setattr(akis, "seans_olustur", seans_olustur)
    monkeypatch.setattr(akis, "HAZIRLA", [(a, adim(a)) for a in ("transkript", "tespit", "adaylar")])
    monkeypatch.setattr(akis, "_analiz_baslat", lambda s: _Surec(cagri, s.name))
    return cagri


def test_hazirla_yeni_seans_adimlari_sirayla_ve_sureleri_yazar(sahte, tmp_path):
    s = akis.hazirla("e36", kaynak=tmp_path / "nvidia")
    assert [c[0] for c in sahte] == ["seans", "analiz başladı", "transkript", "analiz", "tespit", "adaylar"]
    sureler = json_oku(Y.arac(s) / "sureler.json")
    assert [d["adim"] for d in sureler] == ["seans", "transkript", "analiz", "tespit", "adaylar"]
    assert all(d["sn"] >= 0 for d in sureler)


def test_hazirla_var_olan_seansta_tasima_atlanir(sahte, tmp_path):
    s = tmp_path / "seanslar" / "2026-12-01_eski"
    (s / Y.KAYIT).mkdir(parents=True)
    akis.hazirla(str(s))
    assert [c[0] for c in sahte] == ["analiz başladı", "transkript", "analiz", "tespit", "adaylar"]


def test_hazirla_analiz_hatasi_gorunur(sahte, monkeypatch, tmp_path):
    monkeypatch.setattr(_Surec, "returncode", 1)
    s = tmp_path / "seanslar" / "x"
    (s / Y.KAYIT).mkdir(parents=True)
    with pytest.raises(RuntimeError, match="analiz patladı"):
        akis.hazirla(str(s))


def test_hazirla_transkript_hatasinda_analiz_durdurulur(sahte, monkeypatch, tmp_path):
    surecler = []
    monkeypatch.setattr(akis, "_analiz_baslat", lambda s: surecler.append(_Surec([], "x")) or surecler[0])

    def bozuk(s):
        raise RuntimeError("transkript patladı")
    monkeypatch.setattr(akis, "HAZIRLA", [("transkript", bozuk)])
    s = tmp_path / "seanslar" / "x"
    (s / Y.KAYIT).mkdir(parents=True)
    with pytest.raises(RuntimeError, match="transkript"):
        akis.hazirla(str(s))
    assert surecler[0].olduruldu


def test_hazirla_hata_veren_adimda_durur_bitenleri_kaydeder(sahte, monkeypatch, tmp_path):
    def bozuk(s):
        raise RuntimeError("tespit patladı")

    monkeypatch.setattr(akis, "HAZIRLA", [("transkript", lambda s: None), ("tespit", bozuk), ("adaylar", lambda s: None)])
    s = tmp_path / "seanslar" / "x"
    (s / Y.KAYIT).mkdir(parents=True)
    with pytest.raises(RuntimeError, match="tespit"):
        akis.hazirla(str(s))
    assert [d["adim"] for d in json_oku(Y.arac(s) / "sureler.json")] == ["transkript", "analiz"]


def test_uret_derleme_shorts_ve_resolve(monkeypatch, tmp_path):
    cagri = []
    monkeypatch.setattr(akis, "_kurgu", lambda s, sadece, sansursuz, **k: cagri.append(("kurgu", sadece)) or [])
    monkeypatch.setattr(akis, "_resolve", lambda s, sansursuz: cagri.append(("resolve", None)))
    monkeypatch.setattr(akis, "_yayin", lambda s, **k: cagri.append(("yayin", k.get("shorts"))))
    monkeypatch.setattr(akis, "_srt", lambda s: cagri.append(("srt", None)))
    akis.uret(tmp_path)  # Resolve paketi yalnız istenince
    assert cagri == [("kurgu", None), ("srt", None), ("yayin", None)]
    cagri.clear()
    akis.uret(tmp_path, resolve=True)
    assert cagri == [("kurgu", None), ("resolve", None), ("srt", None), ("yayin", None)]
    cagri.clear()
    akis.uret(tmp_path, sadece="shorts", resolve=True)  # Resolve paketi derlemenin zaman çizelgesidir: yalnız Shorts'ta yok
    assert cagri == [("kurgu", "shorts"), ("srt", None), ("yayin", None)]
    cagri.clear()
    akis.uret(tmp_path, sadece="derleme")  # uzun videonun da .srt'si yazılır
    assert cagri == [("kurgu", "derleme"), ("srt", None), ("yayin", None)]


def test_uret_seans_cevaplarina_uyar(monkeypatch, tmp_path):
    cagri = []
    monkeypatch.setattr(akis, "_kurgu", lambda s, sadece, sansursuz, **k: cagri.append(sadece) or [])
    monkeypatch.setattr(akis, "_resolve", lambda s, sansursuz: cagri.append("resolve"))
    monkeypatch.setattr(akis, "_yayin", lambda s, **k: None)
    monkeypatch.setattr(akis, "_srt", lambda s: None)
    tercih.yaz(tmp_path, cikti="derleme", resolve=True)
    akis.uret(tmp_path)
    assert cagri == ["derleme", "resolve"]
    cagri.clear()
    akis.uret(tmp_path, sadece="shorts")  # komuttaki seçim cevabı ezer
    assert cagri == ["shorts"]
    cagri.clear()
    akis.uret(tmp_path, shorts=["a"])
    assert cagri == ["shorts"]


def test_hazirla_kaynak_oyun_klasorunden(sahte, monkeypatch, tmp_path, kanal_klasoru):
    import json
    from tests.conftest import TEST_KANALI
    from tools.kanal import kanal
    veri = json.loads(json.dumps(TEST_KANALI))
    veri["oyunlar"]["carx"]["klasor"] = str(tmp_path / "nvidia")
    (kanal_klasoru / "kanal.json").write_text(json.dumps(veri), encoding="utf-8")
    kanal.cache_clear()
    gelen = {}
    monkeypatch.setattr(akis, "seans_olustur",
                        lambda ad, kaynak, **kw: gelen.update(kaynak=kaynak, **kw) or _yeni(tmp_path, ad))
    akis.hazirla("e36")
    assert gelen["kaynak"] == tmp_path / "nvidia" and gelen["oyun"] == "carx" and gelen["steam"] is None


def test_hazirla_oyun_klasoru_yoksa_hata(sahte):
    from tools.kanal import KanalHatasi
    with pytest.raises(KanalHatasi, match="klasor"):
        akis.hazirla("e36")


def _yeni(tmp_path, ad):
    s = tmp_path / "seanslar" / f"2026-12-09_{ad}"
    (s / Y.KAYIT).mkdir(parents=True)
    return s


def test_uret_tek_short_ve_taslak(monkeypatch, tmp_path):
    """--short: yalnız o Short'lar, Resolve yok, kapak yalnız onlar için; --taslak: kapak/yayın da yok."""
    cagri = []
    monkeypatch.setattr(akis, "_kurgu", lambda s, sadece, sansursuz, **k: cagri.append(("kurgu", sadece, k)) or [])
    monkeypatch.setattr(akis, "_resolve", lambda s, sansursuz: cagri.append(("resolve",)))
    monkeypatch.setattr(akis, "_yayin", lambda s, **k: cagri.append(("yayin", k.get("shorts"))))
    monkeypatch.setattr(akis, "_srt", lambda s: cagri.append(("srt",)))
    akis.uret(tmp_path, shorts=["a"])
    assert cagri == [("kurgu", "shorts", {"shorts": ["a"], "taslak": False}), ("srt",), ("yayin", ["a"])]
    cagri.clear()
    akis.uret(tmp_path, shorts=["a", "b"], taslak=True)
    assert cagri == [("kurgu", "shorts", {"shorts": ["a", "b"], "taslak": True})]


def test_uret_komut_satiri_secenekleri():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "tools.akis", "uret", "--help"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    assert "--short" in r.stdout and "--taslak" in r.stdout
