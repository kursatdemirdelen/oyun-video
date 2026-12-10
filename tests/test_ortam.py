"""Ortam doğrulaması: GPU, CUDA kütüphaneleri, ffmpeg kodlayıcı/filtre, modeller."""
import subprocess
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
MODELLER = KOK / "models"


@pytest.mark.gpu
def test_torch_cuda():
    import torch
    assert torch.cuda.is_available(), "torch CUDA'yı görmüyor: torch'u CUDA indeksinden kur (docs/kurulum-rehberi.md)"
    assert torch.cuda.get_device_name(0)


@pytest.mark.gpu
def test_ctranslate2_cuda():
    import ctranslate2
    assert ctranslate2.get_cuda_device_count() >= 1


@pytest.mark.gpu
def test_ffmpeg_nvenc_ve_libass():
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    enc = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    fil = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    assert "h264_nvenc" in enc
    assert " subtitles " in fil


@pytest.mark.gpu
def test_whisper_yukle():
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3", device="cuda", compute_type="int8_float16",
                         download_root=str(MODELLER))
    assert model is not None


@pytest.mark.gpu
def test_yolo_yukle():
    import numpy as np
    from ultralytics import YOLO
    model = YOLO(str(MODELLER / "yolo26n.pt"))
    sonuc = model.predict(np.zeros((640, 640, 3), dtype=np.uint8), verbose=False)
    assert len(sonuc) == 1
