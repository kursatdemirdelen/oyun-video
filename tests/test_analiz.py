import numpy as np

from tools.analiz import analiz_et, hareket, ses_ozellikleri
from tools.ortak import json_oku
from tools import yollar as Y


def test_ses_sicramasi(ornek_video):
    oz = ses_ozellikleri(ornek_video(sure=6, iz=1, ad="s.mp4"), iz=0, adim=0.5)
    loud = np.array(oz["loud"])
    assert oz["adim"] == 0.5
    assert len(loud) == len(oz["hi"]) == 12
    assert loud[7:].mean() - loud[:5].mean() >= 15


def test_hareket_ayrimi(ornek_video, sabit_video):
    hareketli = np.mean(hareket(ornek_video(sure=3, iz=1, ad="h.mp4")))
    durgun = np.mean(hareket(sabit_video(sure=3)))
    assert hareketli > 5 * max(durgun, 0.01)


def test_mikrofonsuz_kayit(tmp_path, ornek_video):
    seans = tmp_path / "seans"
    (seans / Y.ARAC).mkdir(parents=True)
    ornek_video(sure=2, iz=1, ad="tek iz.mp4", klasor=seans / Y.KAYIT)
    ornek_video(sure=2, iz=2, ad="iki iz.mp4", klasor=seans / Y.KAYIT)
    analiz_et(seans)
    tek = json_oku(seans / Y.ARAC / "tek iz.ozellik.json")
    iki = json_oku(seans / Y.ARAC / "iki iz.ozellik.json")
    assert tek["mik_loud"] is None
    assert len(iki["mik_loud"]) == len(iki["loud"])
    assert tek["video"] == "tek iz.mp4"
    assert len(tek["motion"]) >= len(tek["loud"]) - 1
