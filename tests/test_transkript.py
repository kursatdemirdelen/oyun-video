import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.ortak import Kelime, json_oku
from tools.transkript import model_yukle, ses_cikar, srt_yaz, transkript_cikar, transkript_et
from tools import yollar as Y

KOK = Path(__file__).resolve().parents[1]


def _k(metin, bas, son):
    return Kelime(metin, bas, son, 0)


def test_srt_gruplama(tmp_path):
    kel = [_k("abcdefghi", 1.2 + i * 0.3, 1.4 + i * 0.3) for i in range(6)]
    yol = tmp_path / "a.srt"
    srt_yaz(kel, yol)
    bloklar = yol.read_text(encoding="utf-8").strip().split("\n\n")
    assert len(bloklar) == 2
    assert bloklar[0].splitlines()[1] == "00:00:01,200 --> 00:00:02,300"
    assert bloklar[0].splitlines()[2] == "abcdefghi abcdefghi abcdefghi abcdefghi"
    assert bloklar[1].splitlines()[2] == "abcdefghi abcdefghi"


def test_srt_bosluk_boler(tmp_path):
    kel = [_k("selam", 0.0, 0.4), _k("millet", 0.5, 0.9), _k("naber", 1.9, 2.3)]
    yol = tmp_path / "b.srt"
    srt_yaz(kel, yol)
    bloklar = yol.read_text(encoding="utf-8").strip().split("\n\n")
    assert [b.splitlines()[2] for b in bloklar] == ["selam millet", "naber"]


class _SahteModel:
    def __init__(self):
        self.cagrilar = []

    def transcribe(self, yol, **kw):
        self.cagrilar.append((yol, kw))
        w = SimpleNamespace(word=" selam", start=0.5, end=0.9)
        return iter([SimpleNamespace(words=[w], text=" selam")]), SimpleNamespace(language="tr")


def test_mikrofonsuz_tek_iz(tmp_path, ornek_video):
    seans = tmp_path / "s"
    (seans / Y.ARAC).mkdir(parents=True)
    ornek_video(sure=2, iz=1, ad="tek.mp4", klasor=seans / Y.KAYIT)
    model = _SahteModel()
    transkript_et(seans, model=model)
    dosyalar = sorted(p.name for p in (seans / Y.ARAC).iterdir())
    assert dosyalar == ["tek.iz0.kelimeler.json", "tek.iz0.srt"]
    assert json_oku(seans / Y.ARAC / "tek.iz0.kelimeler.json") == [
        {"metin": "selam", "bas": 0.5, "son": 0.9, "iz": 0}]
    assert model.cagrilar[0][1]["language"] == "tr"
    assert model.cagrilar[0][1]["word_timestamps"] is True
    assert model.cagrilar[0][1]["vad_filter"] is True


@pytest.mark.yavas
@pytest.mark.gpu
def test_ton_kelime_yok(tmp_path, ornek_video):
    wav = ses_cikar(ornek_video(sure=4, iz=1, ad="t.mp4"), 0, tmp_path / "t.wav", konusma_suzgeci=True)
    model = model_yukle()
    assert transkript_cikar(wav, 0, model) == []


@pytest.mark.yavas
@pytest.mark.gpu
def test_gercek_konusma_gpu(tmp_path):
    """Windows TTS (İngilizce) ile GPU çözümleme ve kelime zaman damgaları uçtan uca."""
    wav = tmp_path / "tts.wav"
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SetOutputToWaveFile('{wav}'); $s.Speak('Hello my friend, this is a drift test on the mountain road.'); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    wav16 = ses_cikar(wav, 0, tmp_path / "tts16.wav", konusma_suzgeci=False)
    model = model_yukle()
    kel = transkript_cikar(wav16, 1, model, dil="en")
    metin = " ".join(k.metin.lower() for k in kel)
    assert "drift" in metin and "mountain" in metin
    assert all(k.iz == 1 for k in kel)
    assert all(a.bas <= b.bas for a, b in zip(kel, kel[1:]))
    assert all(k.son > k.bas for k in kel)


def test_mikrofon_izi_null_iki_izli_kayitta_tek_iz(tmp_path, ornek_video, kanal_degistir):
    kanal_degistir(kayit={"mikrofon_izi": None})
    seans = tmp_path / "s"
    (seans / Y.ARAC).mkdir(parents=True)
    ornek_video(sure=2, iz=2, ad="iki.mp4", klasor=seans / Y.KAYIT)
    transkript_et(seans, model=_SahteModel())
    assert sorted(p.name for p in (seans / Y.ARAC).iterdir()) == ["iki.iz0.kelimeler.json", "iki.iz0.srt"]


def test_dil_kanaldan(tmp_path, ornek_video, kanal_degistir):
    kanal_degistir(dil="en")
    seans = tmp_path / "s"
    (seans / Y.ARAC).mkdir(parents=True)
    ornek_video(sure=2, iz=1, ad="tek.mp4", klasor=seans / Y.KAYIT)
    model = _SahteModel()
    transkript_et(seans, model=model)
    assert model.cagrilar[0][1]["language"] == "en"


def test_cpu_transkript_modeli(monkeypatch, kanal_degistir):
    import sys
    import tools.transkript as tr
    cagri = []
    monkeypatch.setitem(sys.modules, "faster_whisper",
                        SimpleNamespace(WhisperModel=lambda *a, **k: cagri.append((a, k)) or "model"))
    monkeypatch.setattr(tr, "cuda_var", lambda: False)
    assert tr.model_yukle() == "model"
    assert cagri[0][0] == ("medium",) and cagri[0][1]["device"] == "cpu" and cagri[0][1]["compute_type"] == "int8"
    kanal_degistir(transkript_modeli="small")
    tr.model_yukle()
    assert cagri[1][0] == ("small",)


def test_oyun_terimleri_ipucu(tmp_path, ornek_video, kanal_degistir):
    kanal_degistir(oyun={"terimler": ["E92", "N54", "swap"]})
    seans = tmp_path / "s"
    (seans / Y.ARAC).mkdir(parents=True)
    ornek_video(sure=2, iz=1, ad="tek.mp4", klasor=seans / Y.KAYIT)
    model = _SahteModel()
    transkript_et(seans, model=model)
    assert model.cagrilar[0][1]["hotwords"] == "E92, N54, swap"


def test_terim_yoksa_ipucu_yok(tmp_path, ornek_video):
    seans = tmp_path / "s"
    (seans / Y.ARAC).mkdir(parents=True)
    ornek_video(sure=2, iz=1, ad="tek.mp4", klasor=seans / Y.KAYIT)
    model = _SahteModel()
    transkript_et(seans, model=model)
    assert model.cagrilar[0][1].get("hotwords") is None


@pytest.mark.parametrize("suzgec", [False, True])
def test_ses_cikar_zaman_boslugunu_korur(tmp_path, suzgec):
    """NVIDIA kayıtlarında ses paketleri arasında zaman damgası boşluğu olabilir; atlanırsa kelime zamanları
    videonun gerisinde kalır (altyazı erken, Short sonu erken kesilir). wav, zaman çizelgesiyle aynı uzunlukta olmalı."""
    from tools.transkript import FF, wav_oku
    kaynak = tmp_path / "bosluklu.mp4"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=2:r=48000",
                    "-af", "asetpts='if(gte(T,1),PTS+2/TB,PTS)'", "-c:a", "aac", str(kaynak)], check=True)
    wav = ses_cikar(kaynak, 0, tmp_path / "b.wav", konusma_suzgeci=suzgec)
    assert len(wav_oku(wav)) / 16000 == pytest.approx(4.0, abs=0.1)
