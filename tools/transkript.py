"""Whisper ile Türkçe, kelime zaman damgalı transkript.

Kullanım: python -m tools.transkript <seans>
Çıktı: analiz/<stem>.iz<N>.kelimeler.json ve .srt (iz 0 = sistem/Discord, iz 1 = mikrofon)
"""
from __future__ import annotations

import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

from tools import yollar as Y
from tools.ilerleme import sirala
from tools.kanal import kanal
from tools.ortak import FF, SES_HIZALA, Kelime, cuda_dll_ekle, cuda_var, incele, json_yaz, mikrofon_var, videolar

KOK = Path(__file__).resolve().parents[1]
SUZGEC = "highpass=f=200,lowpass=f=3800,afftdn"
BOSLUK_SN = 0.8


def ses_cikar(video: Path, iz: int, hedef: Path, konusma_suzgeci: bool) -> Path:
    """İlgili ses izini 16 kHz mono wav olarak çıkarır; sistem izinde konuşma bandı süzgeci. Zaman damgası boşlukları
    sessizlikle doldurulur (`aresample=async`): atlanırsa kelime zamanları videonun gerisinde kalır."""
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    af = ["-af", ",".join([SES_HIZALA, SUZGEC] if konusma_suzgeci else [SES_HIZALA])]
    subprocess.run([FF, "-v", "error", "-y", "-i", str(video), "-map", f"0:a:{iz}", *af,
                    "-ac", "1", "-ar", "16000", str(hedef)], check=True)
    return hedef


def model_yukle():
    """CUDA varsa large-v3 (GPU); yoksa kanal ayarındaki `transkript_modeli` (varsayılan medium) CPU'da int8."""
    gpu = cuda_var()
    if gpu:
        cuda_dll_ekle()  # faster_whisper içe aktarılmadan önce
    from faster_whisper import WhisperModel
    if gpu:
        return WhisperModel("large-v3", device="cuda", compute_type="int8_float16",
                            download_root=str(KOK / "models"))
    return WhisperModel(kanal().transkript_modeli, device="cpu", compute_type="int8",
                        download_root=str(KOK / "models"))


def wav_oku(wav: Path) -> np.ndarray:
    """16 kHz mono 16-bit wav → float32 dizi (PyAV'ye gerek kalmaz; faster-whisper 1.2.1 + av 19 uyumsuz)."""
    with wave.open(str(wav), "rb") as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
            raise ValueError(f"16 kHz mono 16-bit wav bekleniyordu: {wav}")
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


def transkript_cikar(wav: Path, iz: int, model, dil: str = "tr", terimler: list[str] | None = None) -> list[Kelime]:
    """`terimler` (oyun profilinden) her pencereye ipucu olarak verilir (faster-whisper `hotwords`; `initial_prompt`
    yalnız ilk pencereye etki eder, saatlik kayıtta yetmez)."""
    ek = {"hotwords": ", ".join(terimler)} if terimler else {}
    segmentler, _ = model.transcribe(wav_oku(wav), language=dil, beam_size=5,
                                     word_timestamps=True, vad_filter=True, **ek)
    kelimeler = []
    for seg in segmentler:
        for w in seg.words or []:
            metin = w.word.strip()
            if metin:
                kelimeler.append(Kelime(metin, round(w.start, 3), round(w.end, 3), iz))
    return kelimeler


def _zaman(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt_yaz(kelimeler: list[Kelime], yol: Path, satir_max: int = 42) -> None:
    bloklar: list[list[Kelime]] = []
    for k in kelimeler:
        son = bloklar[-1] if bloklar else None
        if son and k.bas - son[-1].son <= BOSLUK_SN and \
                len(" ".join(x.metin for x in son + [k])) <= satir_max:
            son.append(k)
        else:
            bloklar.append([k])
    metin = "".join(f"{i}\n{_zaman(b[0].bas)} --> {_zaman(b[-1].son)}\n{' '.join(x.metin for x in b)}\n\n"
                    for i, b in enumerate(bloklar, 1))
    Path(yol).write_text(metin, encoding="utf-8")


def transkript_et(seans: Path, model=None) -> None:
    seans = Path(seans)
    kendi_modelim = model is None
    if kendi_modelim:
        model = model_yukle()
    try:
        from tools.kanal import seans_oyunu
        terimler = seans_oyunu(seans).terimler
        for v in sirala(videolar(Y.kayitlar(seans)), lambda v: incele(v).sure, "kayıt"):
            for iz in (0, 1) if mikrofon_var(incele(v)) else (0,):
                wav = ses_cikar(v, iz, Y.arac(seans) / f"_{v.stem}.iz{iz}.wav", konusma_suzgeci=(iz == 0))
                kel = transkript_cikar(wav, iz, model, kanal().dil, terimler)
                wav.unlink()
                json_yaz(Y.arac(seans) / f"{v.stem}.iz{iz}.kelimeler.json", kel)
                srt_yaz(kel, Y.arac(seans) / f"{v.stem}.iz{iz}.srt")
                print(f"transkript: {v.name} iz{iz} {len(kel)} kelime", flush=True)
    finally:
        if kendi_modelim:
            del model
            import torch
            torch.cuda.empty_cache()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Kullanım: python -m tools.transkript <seans>")
    transkript_et(Path(sys.argv[1]))
