# Komik editler (efektler)

Kanal klasöründe `stil.md` varsa önce onu oku (kanalın tarzı, sıklık, sevilen/sevilmeyen editler). Öneri akışı:

1. Short'a ve derlemeye giren anların kelimelerini (`.arac/*.kelimeler.json`) tara: yanlış söyleyiş, benzetme,
   abartı, şaşırma, küfür, ani olay. Short'larda katalog kelimesi geçen mim ve sesler:
   `.venv\Scripts\python -m tools.mim oner <seans> [--short <ad> | --uzun]` (katalogda `"kullanma": true` olan önerilmez). Tekrar edilen kelimeler: `.venv\Scripts\python -m tools.efekt tekrarlar <seans>`.
2. `2 - Seçim/edit_listesi.md` yaz: an (kayıt · zaman), edit türü, görsel (konum, giriş, süre), ses (katalog adı),
   nerede (D derleme, S Shorts). Görsel ve sesi kullanıcı sağlar (`malzeme/mim/`, `malzeme/ses/katalog.json`); eksikleri sor.
3. Kullanıcı onaylayınca `kurgu.json`'a üst düzey `efektler` listesi (alanlar: `docs/kurgu-plani.md`):
   - `zaman` kaydın kendi saniyesidir; efekt, o an hangi parçaya düşerse orada (derleme ve Shorts) uygulanır.
     `yalniz: "derleme" | "shorts"` sınırlar.
   - `ses`: katalog adı; `bas`/`sure`/`seviye` katalogu ezer. Mim ve kısa müzik çalarken fon müziği, konuşmalı
     mimde konuşma kısılır. `kapat: true`: ses küfrü kapatır (bip çalmaz, ses kelimeden 0,05 sn önce başlar).
   - `zoom`: `sure` (0,8), `oran` (1,25), `merkez` ([x, y], karenin 0–1 oranı; varsayılan orta). Altyazı büyümez.
   - Araya giren mim: parçada `"mim": "x.mp4"`, video mimde `"mim_kesit": [bas, son]` ile yalnız o saniyeler.
   - `gorsel`: `malzeme/mim/` dosyası; `konum` sag_alt, sol_alt, sag_ust, sol_ust, ust_orta, alt_orta, tam (tam: arka
     plan kararır); `giris` pop, kay, sars, yay (esneyerek oturur), yok; `sure` (2). Dikeyde altyazı bandının üstünde durur.
   - `tekrar`: `kelime`; her söyleyişte büyüyen, renk değiştiren yazı (öncekiler kalır).
   - `donma`: `kelime` (boş olabilir), `sure` (0,7; en çok 2): o anda kare donar, ses susar, ortada tek kelime
     belirir; video `sure` kadar uzar. Punch line anı için, videoda bir-iki kez.
   - Parçaya özel müzik: parçada `"muzik": {"dosya", "bas"?, "seviye"?}` (kanal `malzeme/muzik/`): o parça boyunca fon
     susar. Drift aralarında aksiyon müziği için.
   - Bulanık geçiş: derleme parçasında `"gecis": "bulanik"` → o parçadan sonraki kesim ~0,35 sn yatay bulanıklıkla
     geçer (süre değişmez). Yalnız sahne/yer değişen kesimlerde, seyrek.
4. Sıklık (`edit: normal`): Shorts'ta 30 sn'de 2–4 efekt, derlemede dakikada 1–2. `sade` yarısı, araya giren mim yok;
   `bol` üst sınır ve daha çok mim seçeneği; aynı ses art arda olmaz (`uret` uyarır).
5. Taslakta (`--short <ad> --taslak`) efekt anlarından kare çıkarıp kontrol et.
