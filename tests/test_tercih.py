import subprocess
import sys

import pytest

from tools import tercih
from tools import yollar as Y
from tools.ortak import json_oku, json_yaz


def test_cevapsiz_seans_varsayilan(tmp_path):
    assert tercih.oku(tmp_path) == {"gece": "karisik", "cikti": "hepsi", "sira": "gece", "edit": "normal",
                                    "resolve": False, "anlar": []}


def test_yaz_yalniz_verilenleri_degistirir_oyunu_korur(tmp_path):
    json_yaz(Y.arac(tmp_path) / "seans.json", {"oyun": "carx"})
    tercih.yaz(tmp_path, gece="sohbet", anlar=["RX-7'nin sesi"])
    tercih.yaz(tmp_path, edit="bol", gece=None)
    t = tercih.oku(tmp_path)
    assert (t["gece"], t["edit"], t["anlar"], t["cikti"]) == ("sohbet", "bol", ["RX-7'nin sesi"], "hepsi")
    assert json_oku(Y.arac(tmp_path) / "seans.json")["oyun"] == "carx"


@pytest.mark.parametrize("hatali", [{"gece": "parti"}, {"muzik": "x"}])
def test_gecersiz_cevap(tmp_path, hatali):
    with pytest.raises(ValueError, match=next(iter(hatali))):
        tercih.yaz(tmp_path, **hatali)
    assert not (Y.arac(tmp_path) / "seans.json").exists()


def test_komut_satiri(tmp_path):
    r = subprocess.run([sys.executable, "-m", "tools.tercih", str(tmp_path), "--cikti", "shorts", "--resolve", "evet",
                        "--an", "son viraj", "--an", "takla"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    t = tercih.oku(tmp_path)
    assert (t["cikti"], t["resolve"], t["anlar"]) == ("shorts", True, ["son viraj", "takla"])


def test_komut_satiri_olmayan_seans(tmp_path):
    r = subprocess.run([sys.executable, "-m", "tools.tercih", str(tmp_path / "yok")], capture_output=True, text=True,
                       encoding="utf-8")
    assert r.returncode != 0 and not (tmp_path / "yok").exists()
