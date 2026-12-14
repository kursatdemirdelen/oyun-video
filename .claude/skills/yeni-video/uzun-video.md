# Uzun video

`konusma.md`'yi oku; konu değişince paragrafları bölümlere ayır (genelde 1–3 dk). Konu dışı/istenmeyen laf ayrı
bölüm olsun ki kullanıcı atabilsin (bölüm içinden kesim yok). `2 - Seçim/bolumler.json` yaz:
`[{"no": 1, "baslik": "Spoiler ve tampon", "ozet": "tek satır", "paragraflar": [3, 7]}]` (aralık kapsayıcı, tek
kayıtta, çakışmasız; paragraf atlanabilir). Sonra:

```powershell
.venv\Scripts\python -m tools.bolumler onizle <seans>    # bolum_NN.jpg/.mp4 + bolumler.md; hata varsa düzelt
```

`sira: en_iyi` ise bölümleri en güçlüden başlayarak öner, `gece` ise kayıt sırasını koru.

Kullanıcıya `2 - Seçim/bolumler.md`'yi sun (toplam süreyi söyle, süre sınırı koyma); özetleri okur, yalnız
kararsız kaldıklarını izler. Seçtiği bölümlerden uzun video (sıra kullanıcının; nefes parçaları ve bölüm içi 2 sn+
sessizlik kısaltması otomatik):

```powershell
.venv\Scripts\python -m tools.bolumler derleme <seans> 3 1 5 [--sessiz-kalsin]
```

`kurgu.json`'da `derleme` yazılır, altyazı yok, `olu_kirp: false`; başlık, Short'lar, müzik korunur. Müziği seçerken
sor: konuşmada kısılsın (varsayılan) mı, tamamen sussun mu (`"muzik": {..., "konusmada": "sus"}`; yalnız nefes ve
giriş/bitişte duyulur; sakin müzik için). Yayın taslağına YouTube bölümleri bölüm başlıklarından otomatik girer.
Üretimden sonra `.venv\Scripts\python -m tools.bolumler kesimler <seans>` → `2 - Seçim/kesimler.jpg` (her kesimin
önce/sonra karesi; sıçrama kontrolü).

Üretim: `.venv\Scripts\python -m tools.akis uret <seans> --sadece derleme` (4K). Önce hızlı kontrol:
`.venv\Scripts\python -m tools.kurgu <seans> --onizleme` (720p).

`resolve: True` ise üretim `4 - Resolve/` paketini de yazar (FCPXML + sesler + altyazı + OKU.md). Ses efektleri ayrı
iz (A3), görseller sabit kare (V3); zoom, giriş canlandırmaları, bulanık geçiş ve donma pakete girmez. Araya giren mim
ya da ağır çekim varsa paket atlanır ve uyarı basılır.
