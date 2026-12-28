<div align="center">
  <img src="Akis.png" width="86" height="86" alt="Starlit Akış">
  <h1>Starlit Akış</h1>
  <p><strong>Windows için Türkçe video oynatıcı</strong><br>Uzun bir kayıtta kaldığın yere dön, bir anı işaretle veya kare kare ilerle.</p>
  <p>
    <a href="https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-Setup-x64.msi"><img alt="Windows x64 için kur" src="https://img.shields.io/badge/Windows_x64-Kurulum_%E2%86%93-ffb1bf?style=for-the-badge&amp;labelColor=252b32"></a>
    <a href="https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-Portable-x64.zip"><img alt="Taşınabilir ZIP indir" src="https://img.shields.io/badge/Ta%C5%9F%C4%B1nabilir_ZIP-%E2%86%93-ccdfeb?style=for-the-badge&amp;labelColor=252b32"></a>
    <a href="https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip"><img alt="MCP eklentisini indir" src="https://img.shields.io/badge/Yapay_zek%C3%A2-MCP_ZIP_%E2%86%93-c5d5ff?style=for-the-badge&amp;labelColor=252b32"></a>
  </p>
  <p>
    <a href="https://github.com/hfatih/Starlit-Akis/releases/latest"><img alt="Son sürüm" src="https://img.shields.io/github/v/release/hfatih/Starlit-Akis?label=s%C3%BCr%C3%BCm&amp;style=flat-square&amp;color=bd506e"></a>
    <a href="https://github.com/hfatih/Starlit-Akis/releases"><img alt="GitHub Releases dosya indirmeleri" src="https://img.shields.io/github/downloads/hfatih/Starlit-Akis/total?label=indirme&amp;style=flat-square&amp;color=397867"></a>
    <a href="https://github.com/hfatih/Starlit-Akis/stargazers"><img alt="GitHub yıldızları" src="https://img.shields.io/github/stars/hfatih/Starlit-Akis?label=y%C4%B1ld%C4%B1z&amp;style=flat-square&amp;color=996531"></a>
    <a href="LICENSE"><img alt="GPL v3" src="https://img.shields.io/badge/lisans-GPLv3-42556a?style=flat-square"></a>
  </p>
  <p><a href="README.en.md">English</a> · <a href="https://github.com/hfatih/Starlit-Akis/releases">Sürüm notları</a> · <a href="Akis/Kullanim.txt">Kullanım kılavuzu</a> · <a href="https://github.com/hfatih/Starlit-Akis/issues/new">Hata bildir</a></p>
  <img src="docs/home.png" width="920" alt="Akış ana ekranı, Video aç düğmesi ve son izlenen dosya">
</div>

## [0.10.0](https://github.com/hfatih/Starlit-Akis/releases/tag/v0.10.0) · Konuşma, altyazı ve ağız hareketi

Akış aynı repliği ses, ekrandaki yazı ve karakter hareketi üzerinden inceleyebilir. Uzun bir konuşmanın bölüm sınırında kalan sözcüklerini iki taraftan kontrol eder. Ses var ama metin eksikse daha kısa bir aralığı yeniden dinler.

| Yenilik | Ne işe yarıyor? |
| --- | --- |
| **Whisper Large-v3 Turbo** | İsteğe bağlı NVIDIA hızlandırması. Turbo kuruluysa otomatik denenir. Small ve CPU desteği sürer. |
| **İki ses** | Ses ayrıştırma ve stereo farkındaki ortak kelimeleri karşılaştırır. Çelişkiler görünür kalır. |
| **Türkçe oyun altyazıları** | Kalın harfler için ikinci okuma yapar. Soru ekiyle anlam değişebiliyorsa alternatif sunar. |
| **Konuşan karakter** | Ağız hareketiyle ses değişimini karşılaştırır. Yeterli veri varsa olası zaman farkını verir. |
| **MCP bağlantısı** | Oynatıcı güncellenirken geçici kilitleri yeniden dener. Güncel beceri eski istemci oturumunda ayrı bağlantı kurabilir. |

**0.9.0’dan geçiş** · Akış’ta **Güncelle ve yeniden aç** ile sunucu da yenilenir. Ayarlar, izleme konumları ve kurulu modeller korunur. Yeni bağlantı betiği, Turbo kurucusu ve beceri için [MCP ZIP’ini](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip) eklenti klasörüne çıkar ve beceriyi güncelle. **Turbo-Kur.cmd** model için yaklaşık 1,62 GB, NVIDIA bağımlılıkları henüz kurulmadıysa yaklaşık 1,3 GB daha indirir. [Kurulum ve sınırlar](mcp/README.md)

> $akis-video Videoyu baştan sona izle. Konuşanları numaralandır, her konuşmayı o sırada ekranda olanlarla eşleştir. Emin olmadığın yerleri belirt.

Akış videoyu otomatik bölümlere ayırır. [Codex becerisi](mcp/skills/akis-video/SKILL.md) bölüm bölüm seçilen kareleri okur, konuşmaları ve ses olaylarını aynı zaman çizelgesinde yorumlar. Oynatma konumun değişmez.

| İstediğin inceleme | Nasıl çalışır? |
| --- | --- |
| Tam video | Sıfırdan son ana kadar tarar. Tek istekte 30 saniyeyi aşabilirsin. |
| Hızlı bir sahne veya menü | Ayrıntılı mod saniyede yaklaşık 8 örnek alır ve 10 saniyelik bölümler hazırlar. |
| Konuşma ve ses | Whisper konuşmayı zaman damgalarıyla yazıya döker. YAMNet olası sesleri ve zamanlarını işaretler. |
| Eksik konuşma | Konuşma algılanan bir aralıkta metin yoksa Akış o bölümü farklı ayarlarla tekrar dinler. Çözülemeyen boşlukların zamanlarını bildirir. |
| Konuşmacılar | WeSpeaker aynı taramada benzer sesleri numaralandırır. Kısa veya üst üste binen repliklerde numara eksik ya da hatalı olabilir. |
| Aynı anda iki ses | Conv-TasNet, mono kayıtta da iki ses adayını ayırır. Ayrıntılı modda her iki kanalı yazıya döker. Stereo farkını ayrıca kontrol eder. |
| Ekrandaki karakter | YuNet yüz noktalarını bulur. Akış replik sırasında ağız hareketini izler. Belirgin bir aday varsa kare zamanını ve konumunu döndürür. Dublajda veya oyun animasyonunda yanılabilir. |
| NVIDIA hızlandırması | İsteğe bağlı **GPU-Kur.cmd** ile Whisper, CUDA kullanır. GPU kullanılamazsa CPU’ya döner. Görüntü, OCR ve ses ayrıştırma CPU’da çalışır. |
| Altyazı kontrolü | Seçili gömülü metni veya görüntüdeki açık renkli altyazıyı okur. Ayrıntılı taramada ikinci bir ses okuması da destekliyorsa düzeltme önerir. İlk dökümü korur. |
| MCP bağlantısı | Oynatıcı ve eklenti sürümlerini gösterir. Oynatıcıyı taşıdıysan kendi `mpv.exe` dosyanı `Codex-Bagla.cmd` üzerine bırak. Araç eski ve yeni yolları gösterir, değişiklik için onay ister. |
| Son kare | Paylaşılan video bittiğinde sonraki dosyaya geçmeden durur. Pencere açıkken son bölümü de inceleyebilirsin. |
| Uzun kayıt | İlerlemeyi görebilir, aynı MCP bağlantısında duraklatabilir, sürdürebilir veya iptal edebilirsin. |

**Örnek istek**

> $akis-video Videoyu ayrıntılı tara. Ana konuşmanın altında başka dilde bir ses varsa zamanını yaz. Altyazıyla uyuşmayan sözcükleri ve emin olmadığın yerleri göster.

Bir test kaydında ana konuşma kesilmeden sürerken iki aralıkta İngilizce konuşma duyuldu. İki dil için ayrı metin geldi. Bazı sözcükler tarama aralığına göre değişti. Bu nedenle Akış ek konuşmayı tahmin olarak işaretler. [Sonuç alanları ve sınırlar](mcp/README.md#ses-ve-altyazı-karşılaştırması)

**0.8.0’dan geçiş** · Akış’ı güncelle ve [MCP ZIP’ini](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip) mevcut eklenti klasörüne bir kez çıkar. **Ses-Kur.cmd** eksik iki modeli ekler (yaklaşık 20 MB). Beceriyi yenileyip Codex’i yeniden başlat. Sonraki sürümlerde sunucu kodu doğrudan oynatıcıdan yüklenir. Yeni modeller, Python bağımlılıkları ve beceri dosyası ayrı yönetilir. [Kurulum ve izinler](#yapay-zekâyla-video-inceleme) · [Yedi MCP aracı](mcp/README.md)

### Windows dosya simgeleri

<img align="right" src="docs/video-icon.png" width="84" height="84" alt="Beyaz dosyanın ortasında Akış logosu">

Akış’la açılan videoların dosya simgesinde pembe yıldızlı logo artık beyaz sayfanın ortasında. Windows bir video karesi gösterebildiğinde kendi küçük resmini kullanır. Bu değişiklik varsayılan oynatıcı seçimlerini etkilemez.

Görev çubuğunda açık pencereler **Starlit Akış** adı ve yıldızlı uygulama simgesiyle gruplanır. Eski bir mpv kısayolunu elle sabitlediysen onu kaldırıp çalışan Akış’ı yeniden sabitleyebilirsin.

**0.4.2 veya daha yeni bir sürüm kullanıyorsan** diğer Akış pencerelerini kapat ve **Ayarlar → Güncellemeler → Güncelle ve yeniden aç** seçeneğini kullan.

### Tek tıkla güncelleme

Akış açıldıktan beş saniye sonra ve açık kaldığı sürece altı saatte bir GitHub’daki son kararlı sürümü denetler. Yeni sürüm varsa başlık çubuğunda **Güncelle** düğmesi görünür. İndirme sen tıkladığında başlar.

- **Elle denetlemek** veya otomatik denetimi kapatmak için **Ayarlar → Güncellemeler** menüsünü aç. Ana ekrandayken dişli simgesinden aynı menüye ulaşabilirsin.
- **Güncellemek** için diğer Akış pencerelerini kapat ve **Güncelle** düğmesine bas. İndirme sırasında izleyebilirsin. Akış, sürüm numarasını, dosya boyutunu ve GitHub’ın bildirdiği SHA-256 özetini doğruladıktan sonra konumu kaydedip yeniden açılır.
- **Tercihlerin korunur.** Ses, görünüm, yer imleri, kaydedilmiş kareler ve izleme konumları kalır. Kişiselleştirdiğin `mpv.conf`, `input.conf` ve `menu.conf` da saklanır. **Son izleneni hatırla** kapalıysa ana sayfa açılır. Geçici oynatma listesi yeniden oluşturulmaz.

İnternet yoksa yerel videolarını izlemeye devam edebilirsin. Denetim yalnızca [GitHub Releases](https://github.com/hfatih/Starlit-Akis/releases) bilgisi ister. Video yolların ve tercihlerin gönderilmez.

## Kurulum ve güncelleme

**Windows 10 veya 11, x64.** [MSI paketini](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-Setup-x64.msi) çalıştır. Kurulum yalnızca kendi kullanıcı hesabına yapılır. Masaüstünde ve Başlat menüsünde **Starlit Akış** kısayolu oluşur. Kurulumu tamamladıktan sonra internet gerekmez.

**Taşınabilir kullanım** için [ZIP arşivinin](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-Portable-x64.zip) tamamını yazılabilir bir klasöre çıkar ve `Akis.exe` dosyasını çalıştır. Oynatıcıyı başka bir yere taşırken klasörü bir arada tut.

**0.4.1 veya daha eski sürümlerden geçiş** için 0.10.0’ı bir kez elle kurman gerekir. Önce Akış’ı kapat. Kurulu sürümde yeni MSI’ı çalıştır. Taşınabilir sürümde ZIP içindeki `Starlit-Akis` klasörünün içeriğini mevcut `Akis.exe` dosyasının yanına çıkar. Yer imlerini ve izleme konumlarını korumak için mevcut `portable_config` klasörünü silme.

> Dosyalar kod imzası taşımıyor. Windows yayıncıyı doğrulayamayabilir. İndirdiğin paketin bütünlüğünü [SHA256SUMS.txt](https://github.com/hfatih/Starlit-Akis/releases/latest/download/SHA256SUMS.txt) ile kontrol edebilirsin.

```powershell
Get-FileHash .\Starlit-Akis-Setup-x64.msi -Algorithm SHA256
```

<a id="windows"></a>
## Windows’ta varsayılan oynatıcı olarak seç

1. Akış’ta sağ tıklayıp **Ayarlar → Videoları Akış’la aç** seç. MSI kurduysan aynı kısayolu Başlat menüsünde de bulabilirsin.
2. İlerleme penceresindeki sayaç kaç dosya türünün Akış’a atandığını gösterir. Yardımcı, Windows Ayarları’nda sıradaki uzantıyı açmayı dener. Liste açılmazsa gösterilen uzantıya kendin tıkla.
3. **Starlit Akış** seçimini Windows’ta onayla. Sadece MP4 istiyorsan bu adımdan sonra yardımcıyı kapatabilirsin. Tekrar açtığında zaten atanmış türleri atlar.

Kurulum mevcut oynatıcı ayarlarını değiştirmez. Her türün [son onayını Windows’ta sen verirsin](https://learn.microsoft.com/windows/apps/develop/windows-integration/default-apps-platform). Tek bir uzantıyı doğrudan ayarlamak için bir videoya sağ tıkla ve **Birlikte aç → Başka bir uygulama seç → Starlit Akış → Her zaman** yolunu izle.

**Taşınabilir sürüm** ilk kullanımda Windows’a kaydolmak için onay ister. Aynı bilgisayarda kurulu sürüm de varsa öncelik ondadır. Kayıtlı taşınabilir kopyayı silmeden veya taşımadan önce aşağıdaki kayıt kaldırma komutunu kullan. Yeni konumda yardımcıyı açarak tekrar kaydolabilirsin.

<details>
<summary>Windows’a bildirilen 15 uzantı ve komutlar</summary>

[Uzantı listesi](installer/video-types.txt) · `.mp4`, `.mkv`, `.ts`, `.m2ts`, `.webm`, `.mov`, `.avi`, `.flv`, `.mts`, `.mpg`, `.mpeg`, `.m4v`, `.wmv`, `.ogv`, `.mxf`

Akış’ı varsayılan seçtiğin türlerde Dosya Gezgini, önizleme üretebiliyorsa video karesini ve köşesinde Akış rozetini gösterir. Önizleme yoksa veya küçük simge görünümündeysen Akış logosu beyaz dosyanın ortasında görünür. Rozetin önizlemelerde görünmesi için Dosya Gezgini seçeneklerindeki **Küçük resimlerde dosya simgesini göster** ayarı açık olmalıdır.

PowerShell’i `Akis.exe` dosyasının bulunduğu klasörde aç.

| Komut | İşlev |
| --- | --- |
| `.\Akis.exe --videolari-akisla-ac` | [Yardımcıyı](src/Defaults.cs) ve Windows Ayarları’nı açar. |
| `.\Akis.exe --varsayilan` | Yardımcıyı başlatmadan Windows Ayarları’nı açar. |
| `.\Akis.exe --simgeleri-yenile` | Varsayılan uygulama seçimlerini değiştirmeden dosya simgelerini yeniler. |
| `.\Akis.exe --kaydi-kaldir` | Yalnızca bu taşınabilir kopyanın Windows kaydını kaldırır. |

</details>

## Uzun bir kaydı izlerken

1. Dosyayı pencereye bırak veya **Video aç** ile seç. Tam ekrandan çıkmak için <kbd>F</kbd> kullan. Videoyu tutup başka bir monitöre sürükleyebilirsin.
2. Zaman çizgisinden yaklaşık konumu bul. Tam zamanı biliyorsan <kbd>Ctrl</kbd> + <kbd>G</kbd> ile örneğin `1:25:03` yaz. Yanlış yere atlarsan <kbd>Ctrl</kbd> + <kbd>Z</kbd> ile geri dön.
3. Tekrar bakacağın anı <kbd>Ctrl</kbd> + <kbd>B</kbd> ile işaretle. Yıldızdan yer imlerine dön, kalemle adlarını düzenle.
4. Sağ alttaki ses çubuğunu sürükle. Hoparlöre bir kez tıklayarak sesi kapatıp açabilirsin. **1×** düğmesi hız panelini açar. Normal hıza dönmek için <kbd>Backspace</kbd> yeterli.

| Oynatma hızı | Ses ve ekolayzır |
| :---: | :---: |
| [![Hız paneli ve zaman çizgisi](docs/playback.png)](docs/playback.png) | [![10 bantlı ekolayzır](docs/equalizer.png)](docs/equalizer.png) |
| 0,25× ile 4× arasında seç. İnce ayar 0,05×. | Düz, Konuşma, Bas, Parlak ve Gece profilleri veya özel ayar. |

Görüntülerdeki 240 FPS, test klibinin kaynak kare hızıdır. Ekranda görebileceğin kare sayısını monitör yenileme hızı, donanım, codec ve oynatma hızı da belirler. <kbd>F2</kbd> ile kaynağı, ekran hızını, kullanılan çözücüyü ve kare kaybını kontrol et.

## Görüntü ve performans

| Tuş | Profil | Ne zaman kullanılır? |
| --- | --- | --- |
| **F3** | Otomatik | Açılış ayarı. Kaynak kare hızını, oynatma hızını, çözünürlüğü ve kare kaybını izler. |
| **F4** | Akıcı | GPU yükünü azaltmak için çift doğrusal ölçekleme kullanır. Cam efektini açık panelle sınırlar. |
| **F5** | Kaliteli | Ayrıntılı ölçekleme kullanır. GPU yükü artabilir. |

Sağ tıkla **Ayarlar** menüsünü aç. **Görüntü → Kadraj** ile videoyu sığdırabilir veya kenarlardan kırparak ekranı doldurabilirsin. Varsayılan görünüm en boy oranını korur ve boş kalan kenarları videodan bulanıklaştırır.

**Görünüm** menüsünde vurgu rengi, arayüz boyutu, denetimlerin gizlenme süresi ve panel dokusu bulunur. Sıvı cam ve Buzlu seçenekleri arkadaki görüntüyü örnekler. Mat seçeneği bu efekti kapatır.

<details>
<summary>Ayarlar ekranı ve klavye kısayolları</summary>

![Oynatma, görüntü, ses ve performans seçenekleri](docs/menu.png)

| Kısayol | İşlem |
| --- | --- |
| Boşluk · M | Oynat veya duraklat · Sessize al veya aç |
| F · F11 · Alt + Enter | Tam ekrana gir veya çık |
| Ctrl + O · Ctrl + E · Ctrl + P | Video aç · Listeye ekle · Oynatma listesini aç |
| Ctrl + M · Ctrl + T | Mini oynatıcı · Görünüm |
| Ctrl + J · Ctrl + R | Altyazı yükle · Ekolayzır |
| Ctrl + K · Ctrl + L | Yer imleri · A–B döngüsü |
| Sol / Sağ · Shift + Sol / Sağ | Seçilen aralıkta sar · Bir saniye hassas sar |
| Virgül · Nokta | Önceki kare · Sonraki kare |
| Ctrl + I · Ctrl + S | Medya bilgileri · Kareyi PNG olarak kaydet |
| Ctrl + Q | Konumu kaydet ve çık |

[Tüm kısayollar ve ayarlar](Akis/Kullanim.txt)

</details>

## Yapay zekâyla video inceleme

1. [MCP ZIP](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip) dosyasını kalıcı bir klasöre çıkar. Codex CLI, Windows Python başlatıcısı ve Python 3.13 x64 bu kurulum için uygundur.
2. **Codex-Bagla.cmd** dosyasını çalıştır. Taşınabilir Akış kullanıyorsan kendi `mpv.exe` dosyasını bu komut dosyasının üzerine sürükle. Aynı konumdaki mevcut bağlantıyı yeniden kurman gerekmez.
3. **Ses-Kur.cmd** ile tam tarama için gereken Python ortamını kur veya güncelle. İlk kurulum yaklaşık 520 MB model verisi ve ek bağımlılıklar indirir. Tek kare, altyazı veya kısa görsel önizleme için bu adımı atlayabilirsin. NVIDIA hızlandırması istersen **GPU-Kur.cmd** yaklaşık 1,3 GB ek paket indirir.
4. ZIP içindeki `skills\akis-video` klasörünü `%USERPROFILE%\.codex\skills\` içine kopyala. Özel bir `CODEX_HOME` kullanıyorsan onun `skills` klasörünü seç. Codex’i yeniden başlat.
5. Akış’ta video açıkken **Ctrl+Alt+M** ile paylaşımı başlat. Konuşma ve ortam sesleri için **Ayarlar → Yapay zekâ · MCP → Ses analizine izin ver** seçeneğini aç. Aynı kısayolla paylaşımı durdur.

**Akış normal modda** saniyede yaklaşık 3 örnek alır ve 30 saniyelik bölümler üretir. Her bölümden en fazla dokuz kare seçilir. Kısa olaylar kaçabilir. Küçük bir yazıyı veya geçişi görmek için belirli bir zamanı daha ayrıntılı incelemesini iste.

**Ham ses bilgisayarda kalır.** Bağlı istemci kareleri, altyazıyı, konuşma metnini ve ses etiketlerini modele iletebilir. Büyük taramalarda sonuçlar geçici dosyaya taşınabilir. Video değişince izinler kapanır. İlgili izni kapatınca veya MCP bağlantısı kesilince tarama sonuçları silinir.

[Diğer istemciler, ilerleme, duraklatma ve kaldırma](mcp/README.md)

## Nasıl çalışıyor?

- **[Rust başlatıcı](src/main.rs)** yerel Windows dosya seçicisini açar. Dosya yollarını ayrı argümanlar olarak aynı klasördeki mpv işlemine iletir.
- **[mpv ve Lua](Akis/portable_config/scripts/akis.lua)** desteklenen biçimlerde donanım çözmeyi dener. Otomatik profil, etkin hız 100 kare/sn veya üzerindeyse ya da kare en az 8 milyon pikselse Akıcı ile başlar. Dengeli çalışırken art arda iki ölçümde saniyede en az üç kare kaybı görülürse yükü azaltır.
- **[Zaman çizgisi](Akis/portable_config/scripts/osc.lua)** sürüklerken saniyede en çok 15 anahtar kare araması yapar. Bırakınca hedef zamana hassas arama gönderir. Uzun veya MPEG-TS kayıtlarda okuma hedefi 90 saniyedir. 128 MiB sınırı ve dosyanın zaman damgaları gerçek sonucu etkiler.
- **[Cam efekti](Akis/portable_config/cam.glsl)** ekrandaki panelin boyutunu Lua’dan alır. Arkadaki kareyi GPU üzerinde örnekleyerek köşelerde hafif kırılma uygular. Denetimler gizlendiğinde efekt devreden çıkar.
- **[Güncelleyici](src/Updater.cs)** yalnızca [resmî depodaki kararlı sürümü](src/Release.cs) değerlendirir. Kurulu sürümde Windows Installer’ı kullanır. Taşınabilir sürümde [paket listesindeki dosyaları](src/Install.cs) geçici klasörde hazırlar ve değiştirme hatasında önceki dosyaları geri yüklemeyi dener.

## Kaldırma ve kişisel veriler

Windows’ta **Ayarlar → Uygulamalar → Starlit Akış → Kaldır** yolunu veya Başlat menüsündeki kaldırma kısayolunu kullan. Güncellemeden ve kaldırmadan önce oynatıcıyı kapat.

Kurulum klasörü `%LOCALAPPDATA%\Starlit Akis` altındadır. MSI paketle gelen dosyaları, kısayolları ve Akış’ın uygulama kaydını kaldırır. Aşağıdaki kişisel veriler varsa korunur.

| `portable_config` içindeki dosya | İçeriği |
| --- | --- |
| `son.txt` · `watch_later/` | Son dosya yolu · İzleme konumları |
| `gorunum.json` · `ses.txt` | Görünüm tercihleri · Ses düzeyi |
| `yer-imleri.json` · `Kareler/` | Yer imleri · Kaydedilen PNG dosyaları |

**Son izleneni hatırla** kapatıldığında son dosyanın yolu temizlenir. İzleme konumları ayrı tutulur. Tüm verilerini kaldırmak istiyorsan önce saklamak istediğin kareleri ve imleri ayır. Ardından geride kalan uygulama klasörünü silebilirsin. Taşınabilir sürümde bu klasör ZIP’i çıkardığın yerdedir.

## Kaynaktan derle

Windows x64, PowerShell 7.2 veya üzeri, güncel Rust MSVC araç zinciri, .NET Framework 4.8 ve Windows SDK içeren Visual Studio C++ Build Tools gerekir.

```powershell
git clone https://github.com/hfatih/Starlit-Akis.git
cd Starlit-Akis
pwsh -File .\package.ps1
```

[Derleme betiği](package.ps1) sabitlenmiş mpv ve WiX arşivlerini indirip SHA-256 değerlerini doğrular. Rust başlatıcısını ve Windows için [C# yardımcısını](src/Defaults.cs) derler. Başlatıcı, [dosya türü](installer/GuideTests.cs) ve [güncelleme](installer/UpdateTests.cs) testlerini çalıştırır. Yalnızca paket listesinde yer alan dosyaları dağıtıma ekler. MSI, taşınabilir ZIP, MCP ZIP ve dosya özetleri `dist/` dizinine yazılır.

## Lisans ve katkı

Akış [GPL-3.0-only](LICENSE) ile yayımlanır. [mpv](https://github.com/mpv-player/mpv) ve [rfd](https://github.com/PolyMeilex/rfd) dahil bileşenler için [üçüncü taraf bildirimlerine](THIRD-PARTY.md) bak.

[Hata bildirirken](https://github.com/hfatih/Starlit-Akis/issues/new) sürümü, Windows sürümünü, video biçimini ve tekrar adımlarını ekle. Kişisel yolları ve özel kayıtları paylaşmadan önce gizle.

[Kod imzalama politikası](docs/code-signing.md)
