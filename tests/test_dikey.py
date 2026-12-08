import numpy as np
import pytest

from tools.dikey import kare_kadrajla
from tools.tespit import KESIM_ORAN


def _kare(w=2560, h=1352):
    """Sol yarı kırmızı, sağ yarı mavi, ortada dar beyaz şerit (BGR)."""
    k = np.zeros((h, w, 3), np.uint8)
    k[:, : w // 2] = (0, 0, 255)
    k[:, w // 2:] = (255, 0, 0)
    k[:, w // 2 - 20: w // 2 + 20] = 255
    return k


def test_cikti_boyutu_her_genislikte():
    for cw in (KESIM_ORAN, 0.45, 1.0):
        assert kare_kadrajla(_kare(), 0.5, cw).shape == (1920, 1080, 3)


def test_dar_kesim_merkezi_izler():
    sol = kare_kadrajla(_kare(), 0.0, KESIM_ORAN)
    sag = kare_kadrajla(_kare(), 1.0, KESIM_ORAN)
    assert tuple(sol[960, 540]) == (0, 0, 255) and tuple(sag[960, 540]) == (255, 0, 0)


def test_genis_kesimde_keskin_on_plan_ve_bulanik_arka_plan():
    cikti = kare_kadrajla(_kare(), 0.5, 1.0)
    assert tuple(cikti[960, 540]) == (255, 255, 255)  # ön plandaki şerit keskin
    assert cikti[100, 540].max() < 200                # üstte karartılmış bulanık dolgu
    assert cikti[100, 100].argmax() == 2              # kırmızı kanal: dolgu aynı kareden


def test_kesim_kenari_asmaz():
    kare = _kare()
    assert kare_kadrajla(kare, -3.0, 0.4).shape == (1920, 1080, 3)
    assert kare_kadrajla(kare, 7.0, 0.4).shape == (1920, 1080, 3)
