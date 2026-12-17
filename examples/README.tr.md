# Lehim FIFO örneği

`lehim-fifo.lbl`, kullanıcının sağladığı `lehimFİFO.btw` dosyasının gömülü önizlemesi referans alınarak **elle yeniden oluşturulmuş**, düzenlenebilir bir örnektir. Genel amaçlı `.btw` içe aktarıcı değildir.

## Açma

1. Programı kapatın.
2. `lehim-fifo.lbl` dosyasını uygulamanın veri dizinindeki `library` klasörüne kopyalayın. Varsayılan taşınabilir kurulumda bu klasör `data/library` olur. `--data` kullanıyorsanız o veri dizinini kullanın.
3. Programı açın; kütüphaneden şablonu seçin.
4. Baskı penceresindeki metin değişkenlerini doldurun. Kiosk kullanılıyorsa ayrıca sunucuya ait yazıcı profilini oluşturup şablona `target_printer` atayın.

## Alanlar

- `coz_baslama`: Çöz. başlama tarih/saat
- `coz_bitis`: Çöz. bitiş tarih/saat
- `kullanim`: Kullanım tarih/saat
- `kullanim_bitis`: Kullanım bitiş tarih/saat
- `operator`: Operatör

Alanlar bilerek **manuel metin** değişkenleridir. Tarih hesaplama, FIFO süre kontrolü veya ERP sorgusu yapmazlar. Gerekirse daha sonra iş kurallarına bağlanabilirler. Tüm başlıklar ve değer kutuları ayrı düzenlenebilir nesnelerdir.

## Kaynak incelemesi ve sınırlar

İncelenen dosya BarTender 2016 R4 kaydıdır; metadata ölçüsü **104 × 50,8 mm**, kayıtlı yazıcı **ZDesigner ZT411-300dpi ZPL**. Dosya standart ZIP/XML değildir: okunabilir başlık, gömülü PNG önizlemeler ve zlib ile sıkıştırılmış özel ikili nesne arşivi içerir. Metinlerin bulunması, nesne koordinatlarının ve biçimlendirmelerinin güvenilir biçimde çözüldüğü anlamına gelmez.

Bu örnekte koordinatlar görsel referanstan yaklaşık yeniden kurulmuştur. Orijinaldeki yazıcı fontu yerine yaygın Windows fontları kullanılır. Orijinal veri giriş formları, bağlantılar, betikler, RFID, yazıcı ayarları veya otomatik tarih işlemleri taşınmaz. Orijinal görseldeki etiket dışı gri önizleme alanı ve yuvarlatılmış medya sınırı baskı nesnesi olarak eklenmemiştir. İlk baskıda gerçek ölçüyü ve yazı yerleşimini doğrulayın.

Orijinal `.btw` dosyası ve içindeki bilgisayar/kullanıcıya özgü veriler bu örnekle yeniden dağıtılmaz. Orijinal dosyayı BarTender'da açmadan değiştirmeyin veya üzerine yazmayın.
