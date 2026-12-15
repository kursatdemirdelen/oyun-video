"""Efekt görüntüleri: yakınlaşma, zamanlı görsel, tekrar yazısı ve canlandırmaları."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from tools.cizelge import cizelge_yerlesimi
from tools.efekt_ses import FPS
from tools.kanal import kanal
from tools.ortak import FF, FONT
from tools.sansur import ifade_max
from tools.stil import stil_aktif, stil_fontu, tr_buyuk

KONUMLAR = ("sag_alt", "sol_alt", "sag_ust", "sol_ust", "ust_orta", "alt_orta", "tam")
GIRISLER = ("pop", "kay", "sars", "yay", "yok")
ZOOM_GIRIS, ZOOM_CIKIS = 0.12, 0.2  # sn
ZOOM_VARSAYILAN = (0.8, 1.25)  # süre, oran
GORSEL_SN = 2.0
DIKEY_BANT = (0.36, 0.62)  # dikeyde görsel ve tekrar yazısı alanı (yüksekliğe oran): altyazının altı, arayüzün üstü
POP_SN, KAY_SN, SARS_SN, CIKIS_SN = 0.25, 0.3, 0.35, 0.2
YAY_SN, YAY_TEPE = 0.7, 1.28  # yaylı giriş: bu sürede yerine oturur; en çok bu orana taşar (sprite kutusu)
TEKRAR_KALMA = 0.5  # sn: son söyleyişten sonra yazılar bu kadar kalır
TEKRAR_EN_COK = 6  # ekranda aynı anda en fazla yazı
TEKRAR_RENK = [(255, 255, 255), (255, 255, 255), (255, 220, 60), (255, 150, 40), (255, 80, 60), (255, 60, 60)]


def zoom_ifadesi(efektler: list[dict], cikis: float) -> str | None:
    """zoompan `z` ifadesi (in_time'a bağlı); yakınlaşma yoksa None."""
    terim = []
    for e in efektler:
        if e["tur"] != "zoom":
            continue
        a = e["t"]
        b = min(a + float(e.get("sure", ZOOM_VARSAYILAN[0])), cikis)
        oran = float(e.get("oran", ZOOM_VARSAYILAN[1]))
        terim.append(f"{oran - 1:.3f}*clip(min((in_time-{a:.3f})/{ZOOM_GIRIS},({b:.3f}-in_time)/{ZOOM_CIKIS}),0,1)")
    if not terim:
        return None
    return f"1+{ifade_max(terim)}"


def zoom_filtresi(efektler: list[dict], cikis: float, son: str, boyut: tuple[int, int]) -> tuple[str | None, str]:
    """Görüntüye zamanlı yakınlaşma (altyazıdan önce uygulanır). Döner: (filtre ya da None, yeni etiket)."""
    z = zoom_ifadesi(efektler, cikis)
    if z is None:
        return None, son
    W, H = boyut
    x, y = "iw/2", "ih/2"  # merkezli zoom yalnız kendi süresinde hedefe bakar
    for e in efektler:
        if e["tur"] == "zoom" and e.get("merkez"):
            ara = f"between(in_time,{e['t']:.3f},{e['t'] + float(e.get('sure', ZOOM_VARSAYILAN[0])):.3f})"
            mx, my = e["merkez"]
            x, y = f"if({ara},iw*{mx:.3f},{x})", f"if({ara},ih*{my:.3f},{y})"
    return (f"{son}zoompan=z='{z}':x='clip({x}-iw/zoom/2,0,iw-iw/zoom)':y='clip({y}-ih/zoom/2,0,ih-ih/zoom)':d=1:s={W}x{H}:fps={FPS},"
            f"setsar=1[zm]"), "[zm]"


def _kutu(konum: str, boyut: tuple[int, int], dikey: bool, bant=DIKEY_BANT) -> tuple[int, int]:
    """Görselin en büyük genişlik/yüksekliği (px). Dikeyde köşe görseli bandın %75'ini geçmez."""
    W, H = boyut
    if konum == "tam":
        return (int(W * 0.9), int(H * 0.36)) if dikey else (int(W * 0.78), int(H * 0.8))
    return (int(W * 0.55), int(H * min(0.22, 0.75 * (bant[1] - bant[0])))) if dikey else (int(W * 0.3), int(H * 0.36))


def _merkez(konum: str, w: int, h: int, boyut: tuple[int, int], dikey: bool, bant=DIKEY_BANT) -> tuple[int, int]:
    """Görselin son konumdaki merkezi. Dikeyde üst yazı + altyazı (üstte, ~%35'e kadar) ve Shorts arayüzü (altta)
    boş kalır: görseller `bant` içinde (sığdır düzeninde görüntü bandı)."""
    W, H = boyut
    m = round(W * 0.04)
    if dikey:
        ust, alt = round(H * bant[0]), round(H * bant[1])
        y_orta = (ust + alt) // 2
        if konum == "tam":
            return W // 2, round(H * sum(bant) / 2)
        x = {"sag": W - m - w // 2, "sol": m + w // 2}.get(konum.split("_")[0], W // 2)
        y = {"ust": ust + h // 2, "alt": alt - h // 2}.get(konum.split("_")[1] if "_" in konum else "", y_orta)
        if konum in ("ust_orta",):
            y = ust + h // 2
        if konum in ("alt_orta",):
            y = alt - h // 2
        return x, y
    alt_pay = round(H * 0.2)  # altyazı
    if konum == "tam":
        return W // 2, H // 2
    return {
        "sag_alt": (W - m - w // 2, H - alt_pay - h // 2),
        "sol_alt": (m + w // 2, H - alt_pay - h // 2),
        "sag_ust": (W - m - w // 2, m + h // 2),
        "sol_ust": (m + w // 2, m + h // 2),
        "ust_orta": (W // 2, m + h // 2),
        "alt_orta": (W // 2, H - alt_pay - h // 2),
    }[konum]


def _pop_olcek(t: float) -> float:
    """Pop girişinde ölçek: 0 → 1,12 (0,6·POP_SN) → 1."""
    if t >= POP_SN:
        return 1.0
    a = POP_SN * 0.6
    return 0.3 + (1.12 - 0.3) * t / a if t < a else 1.12 - 0.12 * (t - a) / (POP_SN - a)


def _yay_olcek(t: float) -> float:
    """Yaylı girişte ölçek: sıfırdan büyür, ~%25 taşar, sönümlenerek 1'e oturur (YAY_SN'den sonra tam 1)."""
    if t >= YAY_SN:
        return 1.0
    return 1 - math.exp(-7 * t) * math.cos(16 * t)


def sprite_uret(img, sure: float, giris: str, hedef: Path) -> tuple[Path, int, int]:
    """Görselin canlandırılmış hali (pop/yay ölçeği + çıkış saydamlığı) şeffaf .mov olarak; kutu boyutu w, h."""
    w, h = img.size
    tepe = YAY_TEPE if giris == "yay" else 1.12
    kw, kh = math.ceil(w * tepe) // 2 * 2 + 2, math.ceil(h * tepe) // 2 * 2 + 2
    kare = Path(hedef).with_suffix("")
    kare.mkdir(parents=True, exist_ok=True)
    n = max(1, round(sure * FPS))
    sabit = None
    for i in range(n):
        t = i / FPS
        s = _pop_olcek(t) if giris == "pop" else _yay_olcek(t) if giris == "yay" else 1.0
        alfa = min(1.0, (sure - t) / CIKIS_SN) if sure - t < CIKIS_SN else 1.0
        if giris not in ("pop", "yay") and t < 0.12:
            alfa = min(alfa, t / 0.12)
        if s == 1.0 and alfa == 1.0 and sabit is not None:
            sabit.save(kare / f"{i:04d}.png")
            continue
        tuval = Image.new("RGBA", (kw, kh), (0, 0, 0, 0))
        g = img.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS) if s != 1.0 else img
        if alfa < 1.0:
            a = g.getchannel("A").point(lambda v: round(v * max(alfa, 0)))
            g = g.copy()
            g.putalpha(a)
        tuval.alpha_composite(g, ((kw - g.width) // 2, (kh - g.height) // 2))
        tuval.save(kare / f"{i:04d}.png")
        if s == 1.0 and alfa == 1.0:
            sabit = tuval
    hedef = Path(hedef)
    subprocess.run([FF, "-v", "error", "-y", "-framerate", str(FPS), "-i", str(kare / "%04d.png"),
                    "-c:v", "qtrle", "-pix_fmt", "argb", str(hedef)], check=True)
    for p in kare.iterdir():
        p.unlink()
    kare.rmdir()
    return hedef, kw, kh


def gorsel_hazirla(dosya: Path, konum: str, boyut: tuple[int, int], dikey: bool, oran: float | None = None,
                   bant=DIKEY_BANT):
    """Mim görselini kutuya sığdırır (RGBA PIL görüntüsü; çerçevesiz)."""
    from PIL import Image, ImageOps
    img = Image.open(dosya).convert("RGBA")
    kw, kh = _kutu(konum, boyut, dikey, bant)
    if oran:
        kw = min(int(boyut[0] * float(oran)), boyut[0])
    return ImageOps.contain(img, (kw, kh), Image.LANCZOS)


def yazi_gorseli(metin: str, punto: int, renk, aci: float, font: Path):
    f = ImageFont.truetype(str(font), punto)
    kenar = max(4, punto // 14)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    x0, y0, x1, y1 = d.textbbox((0, 0), metin, font=f, stroke_width=kenar)
    img = Image.new("RGBA", (x1 - x0 + 8, y1 - y0 + 8), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((4 - x0, 4 - y0), metin, font=f, fill=renk, stroke_width=kenar, stroke_fill="black")
    return img.rotate(aci, expand=True, resample=Image.BICUBIC)


def _tekrar_yerlesim(n: int, boyut: tuple[int, int], dikey: bool, bant=DIKEY_BANT) -> list[tuple[int, int, int, float]]:
    """Tekrar yazılarının merkezi, puntosu ve açısı: her yeni yazı daha büyük, sağ-sol dönüşümlü, aşağı iner."""
    W, H = boyut
    out = []
    for i in range(n):
        punto = round((W * (0.10 if dikey else 0.05)) * (1 + 0.22 * i))
        dx = round(W * (0.16 if dikey else 0.12)) * (-1 if i % 2 == 0 else 1)
        y = round(H * ((bant[0] + 0.05 + 0.04 * i) if dikey else (0.16 + 0.11 * i)))
        out.append((W // 2 + dx, y, punto, (-7 if i % 2 == 0 else 6)))
    return out


def katman_ogeleri(efektler: list[dict], cikis: float, boyut: tuple[int, int], dikey: bool,
                   gecici: Path, ad: str, bant: tuple[float, float] | None = None) -> list[dict]:
    """Parçanın görsel ve tekrar yazısı katmanları: {"dosya" (.mov), "x", "y" (sol üst, son konum), "a", "b",
    "giris", "karart"} çıktı zamanında. `bant`: dikeyde görsel alanı (yüksekliğe oran; yoksa DIKEY_BANT)."""
    bant = bant or DIKEY_BANT
    out = []
    for j, e in enumerate(efektler):
        if e["tur"] == "gorsel":
            konum = e.get("konum", "ust_orta" if dikey else "sag_alt")
            giris = e.get("giris", "pop")
            a = e["t"]
            b = min(a + float(e.get("sure", GORSEL_SN)), cikis)
            if b - a < 0.2:
                continue
            img = gorsel_hazirla(kanal().mimler / e["dosya"], konum, boyut, dikey, e.get("oran"), bant)
            mov, kw, kh = sprite_uret(img, b - a, giris, gecici / f"{ad}_g{j}.mov")
            cx, cy = _merkez(konum, img.width, img.height, boyut, dikey, bant)
            out.append({"dosya": mov, "x": cx - kw // 2, "y": cy - kh // 2, "w": kw, "h": kh, "a": a, "b": b,
                        "giris": giris, "karart": konum == "tam", "konum": konum})
        elif e["tur"] == "tekrar":
            anlar = [t for t in e["anlar"] if t < cikis][:TEKRAR_EN_COK]
            if len(anlar) < 2:
                continue
            b = min(anlar[-1] + TEKRAR_KALMA + 0.4, cikis)
            font = stil_fontu("ust") if stil_aktif() else Path(FONT)
            metin = tr_buyuk(str(e.get("yazi") or e["kelime"]))
            metin = metin if metin.endswith(("!", "?")) else metin + "!"
            for i, ((cx, cy, punto, aci), a) in enumerate(zip(_tekrar_yerlesim(len(anlar), boyut, dikey, bant), anlar)):
                renk = TEKRAR_RENK[min(i, len(TEKRAR_RENK) - 1)]
                img = yazi_gorseli(metin, punto, renk, aci, font)
                mov, kw, kh = sprite_uret(img, b - a, "pop", gecici / f"{ad}_t{j}_{i}.mov")
                out.append({"dosya": mov, "x": cx - kw // 2, "y": cy - kh // 2, "w": kw, "h": kh, "a": a, "b": b,
                            "giris": "pop", "karart": False, "konum": "tekrar"})
    return out


def _konum_ifadesi(k: dict, boyut: tuple[int, int]) -> tuple[str, str]:
    """overlay x/y ifadeleri: kay (kenardan), sars (titreme), diğerleri sabit."""
    W, H = boyut
    x, y, a = k["x"], k["y"], k["a"]
    if k["giris"] == "kay":
        bas = (W + 10) if (k["x"] + k["w"] / 2) >= W / 2 else -(k["w"] + 10)
        p = f"clip((t-{a:.3f})/{KAY_SN},0,1)"
        e = f"(1-pow(1-{p},3))"  # ease-out
        return f"{bas}+({x}-({bas}))*{e}", str(y)
    if k["giris"] == "sars":
        g = max(4, round(W * 0.008))
        s = f"if(lt(t-{a:.3f},{SARS_SN}),{g}*sin((t-{a:.3f})*70)*(1-(t-{a:.3f})/{SARS_SN}),0)"
        return f"{x}+{s}", f"{y}+{s}*0.6"
    return str(x), str(y)


def katman_filtresi(katmanlar: list[dict], son: str, ilk_giris: int, boyut: tuple[int, int],
                    cikis: float) -> tuple[list, list[str], str]:
    """Katmanları zaman pencerelerinde yakar (tam ekran görselde arka plan kararır). Döner: (girdiler, filtreler,
    yeni etiket)."""
    girdi, f = [], []
    for i, k in enumerate(katmanlar):
        a, b = k["a"], k["b"]
        if k["karart"]:
            f.append(f"{son}drawbox=x=0:y=0:w=iw:h=ih:color=black@0.55:t=fill:"
                     f"enable='between(t,{a:.3f},{b - CIKIS_SN:.3f})'[kk{i}]")
            son = f"[kk{i}]"
        girdi += ["-i", k["dosya"]]
        x, y = _konum_ifadesi(k, boyut)
        f.append(f"[{ilk_giris + i}:v]setpts=PTS+{a:.3f}/TB[ks{i}];"
                 f"{son}[ks{i}]overlay=x='{x}':y='{y}':eval=frame:eof_action=pass:"
                 f"enable='between(t,{a:.3f},{b:.3f})'[ko{i}]")
        son = f"[ko{i}]"
    return girdi, f, son


def resolve_gorselleri(parcalar: list[dict], boyut: tuple[int, int], kayma: float, klasor: Path) -> list[dict]:
    """Görsel ve tekrar efektlerinin Resolve için sabit tam kare PNG'leri (canlandırma Resolve'a girmez):
    {"dosya", "zaman", "sure", "iz": 3}."""
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    yerlesim, _ = cizelge_yerlesimi(parcalar)
    out = []
    for n, (p, t0, kat) in enumerate(yerlesim):
        if not p.get("efekt"):
            continue
        cikis = round(float(p["sure"]) * kat * FPS) / FPS
        for i, k in enumerate(katman_ogeleri(p["efekt"], cikis, boyut, False, klasor, f"r{n:03d}")):
            tuval = Image.new("RGBA", boyut, (0, 0, 0, 140 if k["karart"] else 0))
            kare = klasor / f"r{n:03d}_{i}.png"
            subprocess.run([FF, "-v", "error", "-y", "-sseof", "-0.25", "-i", str(k["dosya"]), "-frames:v", "1",
                            str(kare)], check=True)
            g = Image.open(kare).convert("RGBA")
            tuval.alpha_composite(g, (max(k["x"], 0), max(k["y"], 0)))
            tuval.save(kare)
            Path(k["dosya"]).unlink()
            out.append({"dosya": kare, "zaman": round(t0 + k["a"] + kayma, 3), "sure": round(k["b"] - k["a"], 3),
                        "iz": 3})
    return out
