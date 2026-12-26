# Görsel parçalar

Videoya eklenen 3B sahneler, yol grafikleri ve geçişler. Remotion + three.js; her parça veriyle çalışır, kanala ya da
videoya özel metin ve görsel burada durmaz.

```powershell
npm install
node uret.mjs <liste.json> <malzeme klasörü> <çıktı klasörü>
```

- **Liste:** `[{ad, parca, sure, saydam, veri}]`. `saydam: true` olan `.mov` (ProRes 4444, alfa), diğerleri `.mp4`.
- **Malzeme klasörü:** `baslik.ttf` (başlık yazı tipi) ve `veri` içinde adı geçen dosyalar.
- `--kare 1.5,3` video yerine o saniyelerin png'sini verir; önce bununla bakmak hızlıdır.
- `--olcek 2` 4K üretir (varsayılan 1080p). Son sözcükler parça adıdır; verilirse yalnız onlar üretilir.
- Kurulu Chrome ya da Edge kullanılır.

| parca | ne yapar | veri |
|---|---|---|
| `rota` | gerçek yükseklik haritasında yolculuk | harita, guzergah, noktalar, bas, son, km, hedef, genelBakis |
| `levha` | otoyol levhası (bölüm başlığı) | yer, km, baslik |
| `gosterge` | kalan km ve hasar | yer, km, hasar, hasarAni |
| `foto` | fotoğrafa derinlik, araya giren yazı | on, arka, satirlar, yazi |
| `kaza` | virajda iki tırın çarpışması | ben, o, soru, benRenk, oRenk |
| `gecis` | iki klip arası geçiş; `tip`: `tir`, `tunel`, `gise` | a, b |
| `sonCikis` | abone şakası: kaçırılan çıkış | levhalar, nav |
| `yazilar` | gerçek görüntünün üstüne sırayla gelen iri yazılar; izleyen sayısı, beğeni hedefi | satirlar, karart, izleyen, hedef |
| `bakanSigir` | beğeni şakası: bakan sürü | soru, cevap, son |

Yükseklik haritası: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/); kullanılan videonun açıklamasında kaynak yazılır.
Remotion bireyler için ücretsizdir; şirket kullanımında [lisansına](https://www.remotion.dev/license) bakılır.
