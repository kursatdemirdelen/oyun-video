# Kapak ve yazı

## Kapak seçenekleri (`kurgu.json`)

Kapak otomatik üretilir; gerekirse elle:

- `kapak_kare`: `{"video", "zaman"}`; yalnız derleme. Otomatik seçim yanlış kareyi bulursa.
- `kapak_mim`: `{"dosya": "x.png"}` ya da `{"dosya": "x.mp4", "zaman": 2.5}`; kapağa küçük mim. Derleme ve Short.
- `kapak_dosya`: seans klasörüne göre yol (ör. `"2 - Seçim/kapak/x.jpg"`); hazır kapak aynen kullanılır, yeniden
  üretimde ezilmez. Derleme ve Short.

## Kanal yazı stili

`kanal.json` → `"yazi": {"ust": {"font": "Anton-Regular.ttf"}, "alt": {"font": "Inter[opsz,wght].ttf", "wght": 500,
"opsz": 20}}`, fontlar kanal klasörünün `malzeme/font/` altında. Yoksa eski görünüm (Arial). Ayrıntı: `tools/stil.py`.
