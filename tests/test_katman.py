from PIL import Image

from tools.katman import yazi_png


def test_kunye_tam_karede_sol_altta(tmp_path):
    for boyut, punto in (((2560, 1440), 34), ((1280, 720), 17)):
        im = Image.open(yazi_png("Müzik: Tangled", tmp_path / "k.png", boyut, punto))
        x0, y0, x1, y1 = im.getchannel("A").getbbox()
        assert im.size == boyut and abs(x0 - 56 * boyut[0] / 2560) <= 2 and x1 < boyut[0] / 2
        assert y0 > boyut[1] * 0.9 and abs(boyut[1] - y1 - 48 * boyut[1] / 1440) <= 2
