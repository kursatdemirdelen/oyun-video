import pytest

from tools.ortak import json_yaz
from tools import yollar as Y


def _seans(tmp_path, motion, kelimeler=(), loud=None, stem="v"):
    """motion/loud: 0.5 sn'lik pencereler. kelimeler: [(iz, bas, son)]"""
    s = tmp_path / "s"
    (s / Y.ARAC).mkdir(parents=True)
    json_yaz(s / Y.ARAC / f"{stem}.ozellik.json",
             {"video": f"{stem}.mp4", "adim": 0.5, "loud": loud or [-40.0] * len(motion), "hi": [0.0] * len(motion),
              "motion": motion, "mik_loud": None})
    for iz in (0, 1):
        json_yaz(s / Y.ARAC / f"{stem}.iz{iz}.kelimeler.json",
                 [{"metin": "söz", "bas": b, "son": e, "iz": i} for i, b, e in kelimeler if i == iz])
    return s


def _p(bas, sure, **ek):
    return {"video": "v.mp4", "bas": bas, "sure": sure, "altyazi": True, **ek}


# 40 pencere = 20 sn; 0-5 sn ve 15-20 sn durgun (motion 1), arası hareketli (10)
DURGUN_KENAR = [1.0] * 10 + [10.0] * 20 + [1.0] * 10


def test_durgun_kenarlar_en_cok_1_5_sn_kirpilir(tmp_path):
    from tools.kirpma import olu_kirp
    s = _seans(tmp_path, DURGUN_KENAR)
    [p] = olu_kirp([_p(2.0, 16.0)], s)  # 2–18 sn: başta 3 sn, sonda 3 sn durgun
    assert p["bas"] == pytest.approx(3.5) and p["bas"] + p["sure"] == pytest.approx(16.5)


def test_hareketli_kenar_kirpilmaz(tmp_path):
    from tools.kirpma import olu_kirp
    s = _seans(tmp_path, DURGUN_KENAR)
    [p] = olu_kirp([_p(6.0, 8.0)], s)
    assert (p["bas"], p["sure"]) == (6.0, 8.0)


def test_konusma_once_0_3_sn_pay_kalir(tmp_path):
    from tools.kirpma import olu_kirp
    s = _seans(tmp_path, DURGUN_KENAR, kelimeler=[(1, 3.0, 3.4), (0, 16.6, 17.0)])
    [p] = olu_kirp([_p(2.0, 16.0)], s)
    assert p["bas"] == pytest.approx(2.5)          # 3.0 - 0.3 = 2.7 → pencere sınırına geri: 2.5
    assert p["bas"] + p["sure"] == pytest.approx(17.5)  # 17.0 + 0.3 = 17.3 → pencere sınırına ileri: 17.5


def test_ozellik_yoksa_ve_kapaliyken_degismez(tmp_path):
    from tools.kirpma import olu_kirp
    s = tmp_path / "bos"
    (s / Y.ARAC).mkdir(parents=True)
    assert olu_kirp([_p(2.0, 16.0)], s) == [_p(2.0, 16.0)]


def test_kisa_parca_en_az_1_sn_kalir(tmp_path):
    from tools.kirpma import olu_kirp
    s = _seans(tmp_path, [1.0] * 40)
    [p] = olu_kirp([_p(0.0, 2.0)], s)
    assert p["sure"] >= 1.0
