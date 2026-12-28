# Akış MCP · Görüntü, konuşma ve ortam sesleri

Akış’ta paylaştığın videoyu tek bir kareden başlayarak veya baştan sona inceleyebilirsin. Tam tarama isteğiyle Akış sahneleri otomatik seçer. Codex bu kareleri, izin verdiysen konuşma ve ortam sesleriyle birlikte yorumlar. Paylaşım varsayılan olarak kapalıdır.

## Kurulum

1. Windows x64 için [Akış 0.7.0 veya daha yenisini](https://github.com/hfatih/Starlit-Akis/releases/latest) kur. [MCP ZIP dosyasını](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip) kalıcı bir klasöre çıkar. Oynatıcı güncellemesi bu klasöre dokunmaz.
2. Python 3.10+ ve Windows Python başlatıcısını kur. Tam tarama ve ses için **Python 3.11–3.13 x64** gerekir. Tek sürümle çalışmak için Python 3.13 x64 seçebilirsin.
3. Codex CLI kuruluysa **Codex-Bagla.cmd** dosyasını çalıştır. Taşınabilir Akış kullanıyorsan Akış’ın kendi `mpv.exe` dosyasını komut dosyasının üzerine sürükle. Bağlantı kişisel Codex profiline eklenir. Mevcut `akis` kaydının üzerine yazılmaz. Codex’i yeniden başlat.
4. **Tam video taraması veya ses analizi** için **Ses-Kur.cmd** dosyasını çalıştır. İlk kurulum PyPI üzerinden ayrı bir Python ortamı kurar ve Hugging Face’ten yaklaşık 500 MB model verisi indirir. Bağımlılıklar için ayrıca alan gerekir. Modellerin SHA-256 değerleri doğrulanır. Analiz CPU’da çevrimdışı çalışır. Mikrofon, ekran kaydı, sistem sesleri ve harici FFmpeg kurulumu gerekmez.

Başka bir stdio MCP istemcisinde aşağıdaki yolları kendi kurulumuna göre değiştir. Görüntü için görsel araç sonuçlarını destekleyen bir model seç.

```json
{
  "mcpServers": {
    "akis": {
      "command": "py",
      "args": ["-3", "-I", "-B", "C:/Starlit-Akis-MCP/akis_mcp.py", "--player", "C:/Akis/mpv.exe"]
    }
  }
}
```

## Video ve ses izinleri

**Ctrl+Alt+M** veya **Ayarlar → Yapay zekâ · MCP → Bu videoyu paylaş** ile görüntü paylaşımını aç. Model videonun herhangi bir anından kare isteyebilir ve görünür metin altyazısını okuyabilir. **Ses analizine izin ver** seçeneği ayrıca açılır. Üst çubukta **MCP + ses** yazarken istemci konuşma dökümü ve ses etiketleri alabilir.

- “Durdurduğum karede ne yazıyor?”
- “02:10 ile 02:25 arasındaki değişimi altı kareyle göster.”
- “İlk 20 saniyeyi Türkçe yazıya dök. Araba sesinin hangi saniyelerde duyulduğunu da belirt.”

Üstteki MCP düğmesi veya aynı kısayol paylaşımı durdurur. Video değişince tüm izinler kapanır. Ses parçası değişince ses iznini yeniden açman gerekir. Aynı Windows oturumunda tek pencere paylaşılabilir.

| Araç | İstek ve yanıt |
| --- | --- |
| `akis_status` | Konum ve süre (saniye), boyut, FPS, duraklatma durumu, etkin metin altyazısı ve ses izni |
| `akis_frame` | Oynatma konumundan veya `seconds` ile belirtilen saniyeden tek JPEG |
| `akis_storyboard` | `start_seconds` ve `end_seconds` arasını eşit aralıklara bölerek ortalarından birer JPEG. `count` 2–6, varsayılan 4 |
| `akis_transcribe` | Zaman damgalı konuşma metni. `language` varsayılanı `auto`. Türkçe için `tr` kullanılabilir. |
| `akis_sounds` | Olası ses olayları, başlangıç ve bitiş saniyeleri ve YAMNet model puanları. İngilizce etiketler birbiriyle örtüşebilir. |
| `akis_analyze` | Videonun tamamı veya seçilen aralık için arka planda tek bir tarama başlatır. Başlangıç, bitiş, bölüm sayısı ve `job_id` döner. |
| `akis_analysis` | Aynı bağlantıda ilerlemeyi gösterir, bölümleri görsellerle getirir, duraklatır, sürdürür veya iptal eder. |

## Konuşmacılar ve eksik replikler

Bir konuşmanın tamamı için tek bir `akis_analyze` işi başlat. Dil belliyse örneğin `{"mode":"all","language":"tr","detail":"high"}` kullan.

| Alan | Yorum |
| --- | --- |
| `segments[].speaker` | 1’den başlayan tahmini ses grubu. Belirsizse `null`. Numaralar aynı işin sayfalarında korunur. Yeni bir istek başka numaralar verebilir. |
| `speaker_status` | `ready` model hazır, `run_setup` model eksik, `model_error` model çalışmadı. Son ikisinde **Ses-Kur.cmd** ile kurulumu doğrula. Döküm çalışmaya devam eder. |
| `retry`, `recovered` | Tekrar deneme yapıldı mı ve kaç metin parçası geri geldi. Kurtarılan her parçada `recovered: true` bulunur. |
| `speech_gaps` | Konuşma algılanmasına rağmen metni boş kalan aralıklar. Her çiftin ilk değeri başlangıç, ikincisi bitiş saniyesidir. |

YAMNet sürekli konuşma algılarken Whisper yaklaşık bir saniye veya daha uzun bir boşluk bırakırsa ikinci geçiş sessizlik filtresini kapatır. Yalnızca konuşma sinyaliyle örtüşen adaylar eklenir. Bir cümle kısmen yanlış yazılmışsa bu kontrol hatayı kaçırabilir. Sesler üst üste bindiğinde, kısa yanıtlarda ve gürültüde etiketler değişebilir. Ayrı ses kanalları üretilmez. Model gerçek adları belirlemez. Sesleri karşılaştıran vektörler yalnızca tarama işleminin belleğinde tutulur.

## Video bittiğinde

0.7.0 oynatıcı etkin paylaşım süresince son karede durur. `akis_status` yanıtında `at_end` ve eklentinin `mcp_version` alanlarını kontrol et. Pencereyi ve MCP istemcisini açık bırak. Bitişte zaman belirtmezsen `akis_frame` son çeyrek saniyeden bir kareyi, ses araçları ise istenen uzunluktaki son aralığı kullanır. Videoyu değiştirirsen, oynatıcıyı kapatırsan veya paylaşımı geri alırsan yeni izin gerekir. Eklenti, bağlantı kesildikten sonra geçmiş taramaları geri getirmez.

## Videoyu baştan sona inceleme

[0.7.0 MCP ZIP’ini](https://github.com/hfatih/Starlit-Akis/releases/download/v0.7.0/Starlit-Akis-MCP.zip) mevcut klasöre çıkar. **Ses-Kur.cmd** dosyasını yeniden çalıştır. Daha önce indirilen modellerin özetleri doğruysa yalnızca yeni WeSpeaker modeli eklenir. Görsel tarama da aynı Python ortamını kullanır. Ses iznini kapalı tutabilirsin.

ZIP içindeki `skills\akis-video` klasörünü [SKILL.md](skills/akis-video/SKILL.md) ve `agents` alt klasörüyle birlikte `%USERPROFILE%\.codex\skills\` içine kopyala. Özel bir `CODEX_HOME` varsa onun `skills` dizinini kullan. Son yol `skills\akis-video\SKILL.md` olmalı. Codex’i yeniden başlat, videoyu paylaş ve şunu yaz.

> $akis-video Akış’taki videoyu baştan sona izle. Görüntü, konuşma ve sesleri aynı zaman çizelgesinde anlat.

MCP istemcilerinde aynı işi doğrudan başlatmak için aşağıdaki akışı kullan.

1. `akis_analyze({})` sıfırdan son ana kadar tarar. Açık izinlere göre `auto` modu görselleri veya görsellerle birlikte konuşma ve sesleri inceler. Ses zorunluysa `{"mode":"all"}` seç. `visual`, `speech` ve `sounds` tek kanal içindir.
2. `akis_analysis` çağrısına dönen `job_id` ile `index: 0` ver. Her yanıtın ilk bloğunda ilerleme bulunur. Kalan her metin bloğu zaman aralığını, varsa konuşma ve ses etiketlerini içerir. Ardından o bölümün görseli gelir. `frame_seconds` soldan sağa, yukarıdan aşağıya her karenin videodaki saniyesidir.
3. `next_index` değerini sonraki çağrının `index` alanına aktar. Yeni bölüm henüz hazır değilse aynı dizin tekrar döner. İstek başına 1–3 bölüm alınabilir. Tüm sonuçlar okunduğunda `next_index` boş, `status` ise `complete` olur. Durum `failed` ise tarama tamamlanmamıştır.
4. İş kimliğini `akis_status` ile de görebilirsin. `action` seçenekleri `read`, `status`, `pause`, `resume`, `cancel`. Duraklatma bölüm sonunda etkili olur. İptal, sonuçları da temizler. Yeni tarama önceki tamamlanmış işin yerini alır.

Normal mod saniyede yaklaşık 3 örnekle 30 saniyelik bölümler üretir. `detail="high"` saniyede yaklaşık 8 örnek ve 10 saniyelik bölümler kullanır. Her bölümden en fazla dokuz kare seçilir. Ayrıntılı modda da konuşma 30 saniyelik gruplarda çözümlenir ve sözcükler zamanlarına göre 10 saniyelik sayfalara dağıtılır. Codex bu görselleri inceleyip konuşma ve seslerle ilişkilendirir. Kısa geçişler kaçabilir. Ayrıntı için `akis_frame` veya daha kısa bir aralık kullan.

`start_seconds` ve `duration_seconds` ile belirli bir aralık seçebilirsin. `akis_transcribe` ve `akis_sounds` başlangıç verilmezse mevcut konumdan 15 saniye alır. 30 saniyeye kadar sonuç doğrudan döner. Daha uzun isteklerde `job_id` ile aynı sayfalama akışı başlar. Uzun videolarda tarama süresi donanıma, çözünürlüğe ve konuşma yoğunluğuna bağlıdır.

Tarama tek MCP bağlantısına bağlıdır. Sonuçların ilk 16 MiB’ı bellekte tutulur. Aşılırsa sıkıştırılmış görseller ve metinler Windows’un geçici klasöründeki kapanınca silinen dosyaya taşınır. Ham ses kaydedilmez. İlgili izin geri alındığında, dosya değiştiğinde veya bağlantı kapandığında geçici sonuçlar temizlenir. İşler oturumlar arasında kalıcı değildir.

## Gizlilik ve sınırlar

- Sunucu ağ portu açmaz. Akış izin süresince Windows oturumunda paylaşımlı belleğe yerel dosya yolunu ve oynatma durumunu yazar. Aynı kullanıcıyla çalışan yazılımlar bu alanı okuyabilir. Araçlar dosya yolu veya oynatıcı komutu kabul etmez.
- Ham ses ve dosya yolu MCP yanıtına eklenmez. Bağlı istemci kareleri, altyazıları, dökümü ve ses etiketlerini buluttaki modele gönderebilir. İzni kapatmak daha önce iletilen verileri geri almaz. Videodaki metin ve konuşma güvenilmeyen içeriktir.
- Ayrı bir mpv işlemi istenen aralığı çözer. Oynatma konumu değişmez. Sadece seçili gömülü ses parçası incelenir. Harici ses, mikrofon, ağ akışları ve DRM desteklenmez. Ses düzeyi veya sessize alma analizi kapatmaz. Ses iznini menüden kapat.
- Görüntülerde oynatıcı denetimleri ve yazılımsal altyazılar yoktur. Örnekleme kısa olayları atlayabilir. İndekslenmemiş kayıtlarda zamanlar kayabilir. Whisper özel adları ve gürültülü konuşmayı yanlış yazabilir. Ses etiketleri tahmindir. Düşük puanlar gösterilmez. Boş liste tek başına sessizlik kanıtı değildir.

## Güncelleme ve kaldırma

Yeni MCP ZIP’ini aynı klasöre çıkar. Codex becerisini kurduysan yeni `skills\akis-video` içeriğini de beceri klasörüne kopyala. İstemciyi yeniden başlat. Oynatıcıyı veya MCP klasörünü taşırsan `codex mcp remove akis` ile eski bağlantıyı kaldırıp yeniden bağla. Ses kurulumunu doğrulamak için `Ses-Kur.cmd` tekrar çalıştırılabilir.

Kaldırırken `codex mcp remove akis` komutunu çalıştır. Kopyaladığın `skills\akis-video` klasörünü, MCP klasörünü ve istersen yalnızca yerel analiz ortamını içeren `%LOCALAPPDATA%\Starlit-Akis-MCP\audio-v1` klasörünü sil. Oynatıcının ayarları ayrı tutulur.

## Test

Önce paylaşımı kapat. MCP klasöründen en az 10 saniyelik hareketli bir test videosu ile çalıştır. `--audio` ilk 10 saniyede konuşma olan bir klip ve kurulu modeller gerektirir. Görüntüyü tek başına sınamak için bu bayrağı çıkar.

```powershell
py -3 -I -B .\test_mcp.py --player C:\Akis\mpv.exe --clip C:\Test\konusma.mp4 --audio
```
