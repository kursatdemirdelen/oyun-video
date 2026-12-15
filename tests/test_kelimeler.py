from tools.kelimeler import eslesen
from tools.ortak import Kelime


def _k(metin, bas, iz=0):
    return Kelime(metin, bas, bas + 0.3, iz)


def test_eslesme_noktalama_ve_tam_kelime():
    kel = [_k("E46.", 1), _k("E46...", 2), _k("E46'yı", 3), _k("ek46", 4), _k("a46", 5), _k("E462", 6),
           _k("GLi'lerle", 7)]
    assert [k.bas for k in eslesen(kel, ["e46"])] == [1, 2, 3]
    assert [k.bas for k in eslesen(kel, ["gli"])] == [7]


def test_cok_kelimeli_kalip():
    kel = [_k("benim", 1), _k("çöp", 2), _k("kamyonum", 2.4), _k("çöp", 5), _k("var", 5.4)]
    assert [k.bas for k in eslesen(kel, ["çöp kamyonum"])] == [2]


def test_buyuk_harf_turkce():
    assert [k.bas for k in eslesen([_k("KARTONCU", 1), _k("Kartoncu,", 2)], ["kartoncu"])] == [1, 2]
