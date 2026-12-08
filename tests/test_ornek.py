"""Açık repo içeriği: örnek kanal geçerli, repoya girecek dosyalarda kişisel veri yok."""
import re
import subprocess
from pathlib import Path

from tools.kanal import kanal_oku

KOK = Path(__file__).resolve().parents[1]

# Dizgeler parçalı yazılır ki bu dosya kendi taramasına takılmasın.
YASAKLI = ["KUR" + "SAT", "Kur" + "sat", "Kür" + "şat", "2122" + "67839", "ma" + "mi", "Oğ" + "uz"]
ORUNTULER = [re.compile(r"C:" + r"\\?Users\\?", re.I), re.compile(r"C:/" + "Users/", re.I),
             re.compile(r"[\w.+-]+@[\w-]+\.(com|net|org|io)\b")]


def test_ornek_kanal_gecerli():
    k = kanal_oku(KOK / "ornek" / "kanal")
    assert k.program == "obs" and k.mikrofon_izi is None
    assert k.oyunlar[k.varsayilan_oyun].takip == "hareket"
    assert k.sozluk.exists()


def _repo_dosyalari() -> list[str]:
    cikti = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=KOK,
                           capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [d for d in cikti.splitlines() if d and not d.startswith("docs/2026-") and (KOK / d).is_file()]


def test_kisisel_veri_yok():
    bulgular = []
    for d in _repo_dosyalari():
        try:
            metin = (KOK / d).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for no, satir in enumerate(metin.splitlines(), 1):
            if any(y in satir for y in YASAKLI) or any(o.search(satir) for o in ORUNTULER):
                bulgular.append(f"{d}:{no}: {satir.strip()[:80]}")
    assert not bulgular, "\n".join(bulgular)
