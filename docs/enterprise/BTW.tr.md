# BTW → düzenlenebilir kurtarma taslağı (deneysel)

## Ne yapar, ne yapmaz?

Bu özellik **yerel BTW nesne arşivini kayıpsız dönüştürmez**. Kayıtlı etiket önizlemesindeki QR/Data Matrix/barkod verilerini ZXing ile çözüp yeni, düzenlenebilir kod nesneleri üretir. Yazıları yerel OCR ile okuyup ayrı metin kutuları oluşturur. Çıktının baskı nesnelerinde sabit bir etiket görüntüsü bulunmaz.

**Bu, orijinal şablonun dinamik işleyişini taşımaz.** Önizlemede eski veya örnek veri olabilir. QR içine birleştirilen kaynak alanlar ayrıştırılmaz; kurtarılan değer tek, düzenlenebilir sabit değerdir. ERP/veritabanı, sayaç, tarih hesabı, betik, form, yazıcı/rulo ayarları ayrıca yeniden kurulmalıdır.

| İçerik | Mevcut davranış |
|---|---|
| QR Code | Okunabiliyorsa veri + yeni QR nesnesi |
| Data Matrix / GS1 DataMatrix | Okunabiliyorsa veri + yeni Data Matrix nesnesi; GS1 bilgisi korunur |
| Code 128, EAN-13/8, UPC-A, Code 39, ITF, Codabar | Desteklenen ve çözülebilen kodlar için yeni barkod nesnesi |
| Metin | OCR ile düzenlenebilir kutu; font, boyut, konum yaklaşık |
| Türkçe karakterler | Arşivde eşleşen metin varsa aksan/harf düzeltmesine yardımcı olur; farklı rakamlar benzerlik tahminiyle değiştirilmez |
| Logo, çizgi, çerçeve, RFID | Dönüştürülmez; kaynak tür ipuçları raporlanır |
| Gizli/kırpılmış veya çözülemeyen kod | Güvenilir aktarım yok; kaynak karşılaştırması gerekir |
| Çok şablonlu/önizlemesiz/uyumsuz dosya | Açık hata ile reddedilir |

Barkodlar yeniden kodlanırken kaynak sembolle aynı maske/modül dizilimini kullanmaları garanti edilmez. İçerik ve fiziksel okunabilirlik ayrıca doğrulanmalıdır. Unicode/binary veya desteklenmeyen GS1 türleri, veri kodlaması güvenle korunamıyorsa atlanır ve raporlanır. GS1 QR / GS1 Code 128 bu yolda desteklenmez.

## Windows kurulumu

Normal tasarımcının ek bağımlılığa ihtiyacı yoktur. Kurtarma için sunucuyu çalıştıran **aynı Python ortamında**:

```powershell
py -m pip install -r requirements-btw.txt
py run.py
```

OCR CPU üzerinde yerel çalışır; dosyalar bulut OCR servisine gönderilmez. Model/bağımlılık kurulumu internet gerektirir; model ağırlıkları RapidOCR paketinden gelir. İlk yükleme zaman alabilir. Hazır taşınabilir/EXE paketine bu opsiyonel bağımlılıklar otomatik dahil edilmiş değildir.

## Uygulama içinden

1. **İçe aktar** düğmesinden `.btw` seçin. Birden fazla dosya/klasör seçilebilir; her dosya ayrı incelenir.
2. Uygun gömülü önizlemeyi seçin; simge veya boş önizleme seçilmediğini kontrol edin.
3. Etiketin üzerine dikdörtgen çizerek gri kenarlıkları hariç tutun veya piksel X/Y/en/boy girin. Fiziksel en/boyu mm olarak doğrulayın.
4. Deneysel kurtarmanın sınırlarını onaylayın.
5. **Üretilen düzenlenebilir taslağı** kaynakla karşılaştırın. Metin/kod sayıları ve çözülmemiş rapor kayıtları gösterilir. Bu kayıt sayıları kesin eksik nesne sayısı değildir.
6. İsterseniz `(BTW draft)` etiketini kütüphaneye kaydedin. Özgün BTW değiştirilmez, aynı adlı mevcut dosyaların üzerine yazılmaz.
7. Tasarımcıda her metin ve kod değerini, konumunu, dönüşünü, fontunu ve ölçüsünü düzeltin. Özellikle dikey metnin yönü kontrol edilmelidir.
8. Baskı ekranı her açıldığında kontrol uyarısı/onayı istenir; kaynak önizlemeyi yalnız karşılaştırma amacıyla açabilirsiniz. Kaynak resim basılmaz.

Bu taslaklar otomatik ERP/kiosk yönlendirmesinde engellenir. Baskı onayı bir erişim güvenliği ya da içerik doğrulama sertifikası değildir; operatörün kontrol sorumluluğunu ortadan kaldırmaz.

## ZIP toplu kurtarma

```powershell
py tools/recover_btw_zip.py "SMT QR.zip" --output "data\btw-drafts"
```

Çıktı klasörü boş olmalıdır. Bu komut:

- ZIP'i dizine açmadan, dosya adlarından yol çalıştırmadan okur;
- Her dosyadan **taslak** üretir; gömülü önizleme seçimi ve beyaz etiket kırpması tahminidir;
- Dosyaları güvenli, numaralı `.lbl` adlarıyla yazar;
- Başarısız dosyaları ve kurtarılan nesne sayılarını `report.json` içinde tutar;
- Hiçbir taslağı baskıya hazır olarak işaretlemez ve baskı göndermez.

İncelemek istediğiniz `.lbl` dosyalarını normal veri dizininizin `library` klasörüne kopyalayarak tasarımcıda açabilirsiniz. Tümünü üretim kütüphanesine kontrolsüz kopyalamayın; önce birkaç örnekle başlayın.

## Sağlanan örnek arşiv üzerinde deneme

381 BTW dosyası incelendi: 365'i BarTender 2016 R4, 16'sı 2016 R7.

- 353 dosyadan düzenlenebilir **taslak** üretildi.
- 28 dosyada okunabilir nesne kurtarılamadı (`btw.no_objects`).
- 1.637 metin kutusu, 324 QR, 35 Data Matrix ve 3 tek boyutlu barkod elde edildi.
- 268 taslakta ek olarak çözülemeyen kaynak kod türü / çizgi / görsel ipucu bulundu.

Bunlar **doğru aktarım veya görsel eşleşme başarı oranı değildir**. OCR metin doğruluğu, tüm kaynak nesnelerin sayımı, otomatik iş kuralları ve fiziksel baskı bu sayılarla doğrulanmış olmaz. 362 kod değerinin uygulamayla gelen kodlayıcılarda yeniden üretilebildiği kontrol edildi; bu da kaynak verinin güncel olduğunu veya fiziksel barkod kalitesini garanti etmez.

## Teknik sınırlar

- 12 MiB kaynak dosya, 16 megapiksel/PNG, 12 önizleme sınırı; PNG parça sınırları/CRC kontrol edilir.
- OCR için görüntü en fazla 1800 piksel kenar / yaklaşık 2 megapiksele indirilir. Çok küçük kod/metinler kaybolabilir.
- Sunucu başına bir kurtarma aynı anda çalışır; diğer istekler `btw.busy` alır.
- Kaynak arşivden sınırlı MFC Unicode metin adayları ve sınıf bildirimleri okunur. Bunlar nesne sayımı/koordinat çözümü değildir.
- Kaynakta bulunan dış yollar, bağlantı dizeleri ve betikler çalıştırılmaz. Kaynak önizlemede görünür veriler taslağa taşınır; hassas şablonları herkese açık paylaşmayın.
- Taslağın `meta.btw` alanı yöntem, kaynak özeti, nesne sayıları ve karşılaştırma önizlemesi içerir; `meta.requiresReview` her zaman true olur.
- Çizgi/logo gibi eksik nesnelerin asıl kaynaklarından ayrıca aktarılması gerekir. Tam yerel BTW nesne dönüşümü hâlâ tamamlanmış değildir.

## Hata teşhisi

`btw.recovery_failed` yanıtı artık örneğin `ocr-model-load`, `ocr-recognition`, `barcode-properties` aşamasını ve istisna türünü gösterir. API ve normal loglara özgün istisna metni/etiket verisi dökülmez.

Sunucuyu kapattıktan sonra aynı ortamda yerel kontrol:

```powershell
.\.venv\Scripts\python.exe tools/diagnose_btw.py
.\.venv\Scripts\python.exe tools/diagnose_btw.py --sample-name "Mitrona_NM.SMD.NTK.0001_PCBQR_KOLI.btw"
```

İkinci komut varsayılan olarak proje kökündeki `SMT QR.zip` arşivini okur; dosya çıkarmaz ve baskı göndermez. Ayrı dosya için `--file "C:\etiketler\ornek.btw"` kullanılabilir. Teşhis, sürümleri ve gerçek barkod/OCR başlangıç denemelerini içerir. CLI'nin tam traceback çıktısı yerel yollar veya veri içerebilir; paylaşmadan önce inceleyin. Linux'ta geçen bir test Windows ortamının doğrulandığı anlamına gelmez.

### ZXing açı alanı uyumluluğu

ZXing-C++ 3.0.0 Python sonucunda `orientation`, daha yeni sürümlerde `rotation` alanı bulunur. Kurtarma her ikisini de destekler; eksik/geçersiz açı bilgisi sessizce sıfır kabul edilmez. `barcode-properties / AttributeError` ve eski kodda `result.rotation` satırını gösteren hatada paketleri yeniden kurmak yerine `app/btw_recovery.py` dosyasını güncelleyin. Teşhis aracı artık kod çözmenin yanında bu özellik eşlemesini de sınar.
