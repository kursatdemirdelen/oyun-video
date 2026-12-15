import os
import time

import pytest

from tools import yollar as Y
from tools.onbellek import Onbellek, eskileri_sil, komut_anahtari


def test_anahtar_ara_dosyanin_adina_degil_icerigine_bakar(tmp_path):
    (tmp_path / "p001.ass").write_text("merhaba")
    (tmp_path / "p002.ass").write_text("merhaba")
    (tmp_path / "p003.ass").write_text("selam")
    a, b, c = (komut_anahtari(["-vf", f"subtitles=filename={p}.ass"], tmp_path, p) for p in ("p001", "p002", "p003"))
    assert a == b != c


def test_anahtar_girdi_dosyasi_degisince_degisir(tmp_path):
    mim = tmp_path / "mim.mp4"
    mim.write_bytes(b"1")
    a = komut_anahtari(["-i", mim])
    mim.write_bytes(b"22")
    assert komut_anahtari(["-i", mim]) != a != komut_anahtari(["-i", mim, "-t", "1"])


def test_al_bir_kez_uretir_yarim_kalan_girmez(tmp_path):
    onb, cagri = Onbellek(tmp_path / "o"), []

    def yaz(y):
        cagri.append(y)
        y.write_bytes(b"klip")
    assert onb.al("a", yaz) == onb.al("a", yaz) and len(cagri) == 1

    def bozuk(y):
        y.write_bytes(b"yarim")
        raise RuntimeError("x")
    with pytest.raises(RuntimeError):
        onb.al("b", bozuk)
    assert [f.name for f in (tmp_path / "o").iterdir()] == ["a.mov"]


def test_temizle_kullanilmayani_siler(tmp_path):
    Onbellek(tmp_path).al("eski", lambda y: y.write_bytes(b"1"))
    onb = Onbellek(tmp_path)
    onb.al("yeni", lambda y: y.write_bytes(b"2"))
    onb.temizle()
    assert [f.name for f in tmp_path.iterdir()] == ["yeni.mov"]


def test_eski_seansin_onbellegi_silinir_bu_seansinki_kalir(tmp_path):
    k = {ad: tmp_path / ad / Y.ARAC / Y.PARCA / "uzun" for ad in ("eski", "taze", "bu")}
    for ad, yol in k.items():
        yol.mkdir(parents=True)
        if ad != "taze":
            os.utime(yol, (time.time() - 30 * 86400,) * 2)
    eskileri_sil(tmp_path, tmp_path / "bu")
    assert {ad: yol.exists() for ad, yol in k.items()} == {"eski": False, "taze": True, "bu": True}
