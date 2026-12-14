# Fabrika entegrasyonu — ilk aşama

Bu sürüm bir Enterprise/BarTender eşdeğerliği veya tüm yazıcı modelleri için uyumluluk sertifikası değildir. MIT bildirimi korunmuştur.

## Kurulum

1. `config.example.json` dosyasını veri dizinine **enterprise.json** olarak kopyalayın (`--data` ile belirlenir). Dosya yoksa eski masaüstü davranışı korunur.
2. Sunucu ortamında birbirinden farklı, rastgele ve uzun `LABELPRINT_ADMIN_TOKEN` ve `LABELPRINT_OPERATOR_TOKEN` değerleri tanımlayın. Eksikse Enterprise başlamaz. Anahtarları repoya koymayın.
3. ODBC kullanacaksanız `pip install pyodbc`, işletim sistemi ODBC sürücüsü ve salt-okunur ERP hesabı gerekir. Bağlantı dizesini `FACTORY_ERP_ODBC` ortam değişkenine koyun. Sorgu yalnız sunucu yöneticisi tarafından tanımlanır ve tek `?` parametresi alır. PostgreSQL henüz desteklenmez.
4. `python run.py --server --host 0.0.0.0 --port 8803 --data ./data` ile başlatın. Masaüstü varsayılanı güvenlik için **127.0.0.1** olarak kalır. LAN için sunucu modunu kullanın; pencere kapanmasına bağlı sonlandırma uygulanmaz.
5. Operatör `/kiosk.html`, mühendis `/` adresini açar. Tasarımcı ilk yetkisiz API yanıtında yönetici anahtarını sorar (yalnız bellekte saklanır; yanlış girişte sayfayı yenileyin). Kiosk anahtarı parola alanında tutulur, tarayıcı deposuna yazılmaz.

**Güvenlik:** Sunucuyu internete doğrudan açmayın. TLS sonlandıran ters proxy, ağ segmentasyonu ve güvenlik duvarı kullanın; HTTP üzerinde anahtarlar şifrelenmez. Proxy Authorization başlığını iletmelidir. Bu temel paylaşımlı anahtar sistemi kullanıcı bazlı hesap, oturum, denetim veya hız sınırlama sistemi değildir. Statik tasarım ekranı erişilebilir olsa da operatör anahtarı ile tasarım/değişiklik, ayarlar, ham komutlar ve eski baskı API'leri sunucu tarafından reddedilir. Admin tüm eski API'lere erişir.

## Şablon ve yazıcılar

Gerçek şablon uzantısı `.lbl` (JSON). Şablon köküne `"target_printer": "Zebra_Hat_1"` ekleyin. Profilleri enterprise.json içinde yönetin, değişiklikten sonra sunucuyu yeniden başlatın. Operatör gönderdiği ayarlarla hedefi değiştiremez. Kiosk tarayıcıdan gelen bitmapleri kabul eder: bu bir tasarım bütünlüğü/kriptografik içerik doğrulama sistemi değildir; güvenilmeyen istemciler için sunucu render motoru gerekir.

- TSC: mevcut TSPL RAW Windows veya TCP yolu.
- Zebra: raster ZPL (`^GFA`) RAW Windows veya TCP yolu; gelişmiş medya/kesici ayarları bu ilk ZPL motorunda uygulanmaz.
- Argox: Windows'a kurulu uygun sürücüyle GDI. **PPLB ham komut üretimi yoktur.** Seagull sürücüsü dağıtıma dahil değildir.
- DPI'ı gerçek kafa çözünürlüğüyle eşleyin. Kiosk tek etiket sayfası basar; tasarımcının çok sütunlu rulo yerleşimi kioskta yoktur. Donanımda ölçü, yön, medya ve barkod okunabilirliğini test edin.
- Kiosk manuel alanlar ve ERP iş emri aramasını destekler; `{alan}` ve rehberdeki `{{alan}}` kullanımı desteklenir. Aynı verinin kopyaları basılır; **seri sayaç ilerletme yoktur**. Sunucuya gönderilen işler mevcut history.db içine yazılır. Başarı fiziksel çıktı teyidi değildir; belirsiz hatada otomatik yeniden denemeyin.

REST ERP alternatifi: `erp` için `{"kind":"rest","url":"https://erp.example/label","mapping":{"urun_adi":"product_name"}}`. Sunucu URL'ye `work_order` sorgu parametresi ekler; JSON nesnesi bekler. Bu aşamada REST kimlik doğrulaması yapılandırması yoktur. ERP endpoint'i üretim ağından erişilebilir olmalıdır. Hata yanıtlarında bağlantı sırları gösterilmez.

## TXT / CSV izleme — yalnız kuyruk girişi

Enterprise yapılandırmasına `"watch_folder": "C:/Etiket_Kuyrugu"` veya sunucunun erişebildiği UNC yolu ekleyin. Servis hesabına klasör izinleri verin. Uzantı `.txt` ya da `.csv`, içerik UTF-8, **başlıksız ve `|` ayrımlı** olmalıdır:

```text
Urunler/Etiket.lbl|ABC123|0001|5
```

Her satır şablon yolu, ürün kodu, seri no, adet içerir. İzleyici iki taramada boyutu/mtime'ı değişmeyen dosyayı alır; üretici dosyayı geçici uzantıyla yazıp atomik yeniden adlandırmalıdır. Doğrulanmış işler `data/queue/*.json` içinde `pending` durumunda saklanır. Kaynak `KuyrugaAlinanlar/`, hatalı dosya `Hatalilar/` altına taşınır. Çökme sonrası `.processing` dosyaları otomatik tekrar denenmez; operatör incelemesi gerekir.

**Bu aşamada kuyruk tüketicisi, başsız render motoru, seri numarası rezervasyonu ve otomatik baskı yoktur.** Dosyalar basılmış sayılmaz ve `Islenenler` olarak işaretlenmez. Tam otomasyon için bunların ayrı bir işçi servisiyle eklenmesi gerekir. Belirsiz ağ/baskı hatalarında tam-bir-kez fiziksel baskı garantisi verilemez.

## Paketleme ve doğrulama

Windows'ta mevcut paketleme altyapısını esas alın. Basit PyInstaller başlangıcı: `pyinstaller --noconsole --onefile --add-data "web;web" run.py --name FabrikaEtiketPro`. Hedef makinede yazıcı/ODBC sürücüleri yine gereklidir. Opsiyonel bağımlılıkların ve sürücülerin lisans/dağıtım şartlarını ayrıca kontrol edin.

Test: `python -m pytest -q`. Ağdaki gerçek ERP, Windows GDI, UNC ve fiziksel yazıcı testleri bu depodaki birim testlerinin yerini tutmaz.
