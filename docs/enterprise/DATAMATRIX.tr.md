# Data Matrix / GS1 DataMatrix

Araç çubuğundaki **Data Matrix** aracını (D) seçip etikete çizin. Özellikler panelinde:

- **Data Matrix ECC 200**: normal içerik, örneğin `ABC123`.
- **GS1 DataMatrix**: parantezli GS1 uygulama tanımlayıcıları. Örnek:
  `(01)09506000134352(17)270101(10)LOT123(21)SER001`

Örnekte (01) GTIN, (17) YYMMDD son kullanma tarihi, (10) lot, (21) seri numarasıdır.
GTIN kontrol hanesi ve alan biçimleri kodlayıcı tarafından doğrulanır. FNC1 ve değişken uzunluklu alan ayırıcıları kodlayıcı tarafından eklenir. Parantezleri elle ASCII GS karakterleriyle değiştirmeyin. GS1 şirket/ürün numaralarının tahsisi veya iş kuralları bu doğrulamanın kapsamında değildir.

Değişkenler mevcut şablon biçimiyle kullanılabilir: `(01){gtin}(17){skt}(10){lot_no}`. SKT değeri YYMMDD olmalıdır; GG.AA.YYYY gösterimi GS1 (17) alanına uygun değildir. Tasarım sırasında henüz çözümlenmemiş değişkenlerde hata kutusu görülebilir; baskıdan önce alanlar doldurulmalıdır.

Kod siyah/beyaz, ECC 200 biçiminde üretilir. Eleman sınırları içinde en az bir modüllük beyaz sessiz bölge bırakılır. Baskıda modüller tam yazıcı noktalarına oturtulur. Boyut bir noktaya dahi izin vermiyorsa baskı durdurulur; bu kontrol belirli sektörlerin minimum modül genişliği şartlarını garanti etmez. Kullanılan DPI, rulo, hız ve koyuluk ayarlarıyla gerçek bir okuyucuda test edin. Üst üste binen başka nesneler sessiz bölgeyi kapatmamalıdır.

Normal mod için ilk testleri ASCII ürün kodlarıyla yapın. Çok dilli içerikte karakter kodlamasını hedef okuyucuyla ayrıca doğrulayın. Kodlayıcı yerel `web/vendor/bwip-js-min.js` dosyasından yüklenir; internet gerekmez. Şablonlar `.lbl` içinde `type: "datamatrix"`, `gs1: true/false` olarak saklanır; eski uygulama sürümleri bu yeni öğeyi çizemez.

## Testler

- `node tests/test_datamatrix.cjs`: depoya dahil tarayıcı kodlayıcısıyla normal/GS1 üretimi ve hatalı veri kontrolleri.
- `python -m pytest -q`: Node varsa aynı testleri de çalıştırır.
- Opsiyonel bağımsız çözümleme testi: `pip install zxing-cpp pillow`. Normal kodun `]d1`, GS1 kodunun `]d2` kimliği ve lot/seri arasındaki GS ayırıcısı doğrulanır.

## BarTender aktarımı

Bu değişiklik `.btw` desteği içermez. Paylaşılan ekran görüntüsü etiketin görünümünü gösterir; düzenlenebilir nesneleri, veri kaynaklarını, fontları ve koşulları içermez. Sonraki aşama için hassas verileri temizlenmiş gerçek `.btw` dosyası, BarTender sürümü ve mümkünse PDF çıktısı gerekir. Kayıpsız doğrudan dönüşüm dosya incelemesi yapılmadan vaat edilemez. PDF/görseli arka plan olarak kullanmak, şablonu düzenlenebilir nesneler olarak aktarmakla aynı şey değildir. Deneme sürümü filigranı otomatik kaldırılmaz.
