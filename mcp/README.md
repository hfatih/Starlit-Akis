# Akış MCP · Görüntü, konuşma ve ortam sesleri

Akış’ta paylaştığın videoyu tek bir kareden başlayarak veya baştan sona inceleyebilirsin. Tam tarama isteğiyle Akış sahneleri otomatik seçer. Codex bu kareleri, izin verdiysen konuşma ve ortam sesleriyle birlikte yorumlar. Paylaşım varsayılan olarak kapalıdır.

## Kurulum

1. Windows x64 için [Akış 0.10.1 veya daha yenisini](https://github.com/hfatih/Starlit-Akis/releases/latest) kur. [MCP ZIP dosyasını](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip) kalıcı bir klasöre çıkar. Oynatıcı güncellemesi bu klasöre dokunmaz.
2. Python 3.10+ ve Windows Python başlatıcısını kur. Tam tarama ve ses için **Python 3.11–3.13 x64** gerekir. Tek sürümle çalışmak için Python 3.13 x64 seçebilirsin.
3. Codex CLI kuruluysa **Codex-Bagla.cmd** dosyasını çalıştır. Taşınabilir Akış kullanıyorsan Akış’ın kendi `mpv.exe` dosyasını komut dosyasının üzerine sürükle. Bağlantı kişisel Codex profiline eklenir. Bağlantı komutu önce oynatıcıdaki MCP paketini yükleyip sürümü doğrular. Standart kayıtta başlatıcı değiştiyse onay istenir. Özel ayarlı veya devre dışı kayıtlar korunur. Yeni kayıtlarda `--require-bundle`, Akış 0.9+ içindeki sunucuyu zorunlu tutar. Oynatıcı paketi okunamazsa eski bir klasör kopyasıyla devam etmez.
4. **Tam video taraması veya ses analizi** için **Ses-Kur.cmd** dosyasını çalıştır. İlk kurulum PyPI üzerinden ayrı bir Python ortamı kurar ve Hugging Face’ten yaklaşık 520 MB model verisi indirir. Bağımlılıklar için ayrıca alan gerekir. Modellerin SHA-256 değerleri doğrulanır. Analiz çevrimdışı çalışır. Varsayılan kurulumda CPU kullanılır. Mikrofon, ekran kaydı, sistem sesleri ve harici FFmpeg kurulumu gerekmez.
5. **İsteğe bağlı NVIDIA hızlandırması** için güncel sürücüyle **GPU-Kur.cmd** çalıştır. Yaklaşık 1,3 GB ek CUDA 12 ve cuDNN 9 paketi indirilir. Whisper önce GPU’yu dener. Başlatma veya çıkarım hatasında CPU ile yeniden dener. Yalnızca CPU için MCP işleminin ortamında AKIS_DEVICE=cpu ayarla. Görüntü, OCR, ses ayrıştırma ve ses etiketleme CPU’da kalır.
6. **Whisper Large-v3 Turbo** için aynı ZIP’ten **Turbo-Kur.cmd** çalıştır. Önce temel ortamı ve GPU bağımlılıklarını denetler. Turbo yaklaşık 1,62 GB ek indirme gerektirir. Daha önce kurulan Small korunur. İndirme yalnız kurulumda yapılır.

## Model seçimi ve değerlendirme

- Otomatik mod, kuruluysa NVIDIA CUDA üzerinde Large-v3 Turbo kullanır. Model yüklenemezse CUDA üzerinde Small dener. CUDA başlatılamazsa veya çıkarım başarısız olursa CPU üzerinde Small kullanır. CPU varsayılanı Small’dur. MCP ortamında AKIS_MODEL=small ile küçük modeli seçebilirsin. Turbo’yu CPU’da özellikle denemek için AKIS_DEVICE=cpu ve AKIS_MODEL=large-v3-turbo ayarla.
- speech_model, speech_device, model_fallback ve device_fallback kullanılan modeli, işlem birimini ve olası geri dönüş nedenlerini gösterir. Ses ayrıştırma, OCR ve yüz işaretleri CPU’da çalışır.
- Otuz saniyelik bölümlerin sınırındaki konuşmalar iki taraftan bağlamla okunur. Her kelime zamanına göre tek sayfaya düşer. Çözülemeyen konuşma aralıklarında farklı başlangıçlı kısa bir okuma daha denenir. recovered ile eklenenleri ve speech_gaps ile kalan boşlukları kontrol et.
- Ağız hareketiyle ses enerjisi değişimi arasındaki ilişki yeterince güçlüyse visual_speaker.sync altında lag_ms, correlation ve samples gelir. ±250 ms içinde 50 ms adımlarla yapılan bu tahmin oynatma hızını veya ses gecikmesini değiştirmez. Pozitif değer görüntünün sesten sonra geldiğini gösterir. Kısa, belirsiz veya karışık seslerde sync boş kalabilir. Rol ve kimlik belirlemek için tek başına yeterli değildir.
- voice_pairs içindeki stereo_check, aynı zaman ve dildeki stereo farkıyla karşılaştırır. shared_words ortak sözcüklerdir. Konuşmacı numarası turn_continuity temelliyse iki komşu ve ses benzerliği birlikte kullanılmıştır. Bu etiketler de tahmindir.
- Kalın yazı için iki farklı görüntü okuması karşılaştırılır. close, normalize benzerliğin en az %90 olduğu eksik eşleşmedir. question_candidate Türkçe soru parçacığı veya kişi ekinde ekrandaki yazının desteklediği olası okumadır. İlk ses dökümü değişmez. uncertain_end son sözcüğün doğrulanamadığını bildirir.

Başka bir stdio MCP istemcisinde aşağıdaki yolları kendi kurulumuna göre değiştir. Görüntü için görsel araç sonuçlarını destekleyen bir model seç.

```json
{
  "mcpServers": {
    "akis": {
      "command": "py",
      "args": ["-3", "-I", "-B", "C:/Starlit-Akis-MCP/akis_mcp.py", "--player", "C:/Akis/mpv.exe", "--require-bundle"]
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

YAMNet sürekli konuşma algılarken Whisper yaklaşık bir saniye veya daha uzun bir boşluk bırakırsa ikinci geçiş sessizlik filtresini kapatır. Yalnızca konuşma sinyaliyle örtüşen adaylar eklenir. Bir cümle kısmen yanlış yazılmışsa bu kontrol hatayı kaçırabilir. Sesler üst üste bindiğinde, kısa yanıtlarda ve gürültüde etiketler değişebilir. Ham ses kanalları dışarı verilmez. Model gerçek adları belirlemez. Sesleri karşılaştıran vektörler yalnızca tarama işleminin belleğinde tutulur.

## Üst üste konuşma ve ekrandaki karakter

Ayrıntılı taramada (mode="all", detail="high") aynı zaman aralığını farklı kanıtlardan kontrol et.

| Alan | Yorum |
| --- | --- |
| `overlap_review` | Durum yanıtında `true` ise kısa döküm ve ayrıntılı tarama, örtüşen konuşmaları farklı sürelerle tekrar dinleyebilir. İlgili satırlarda `supported` en az iki okumada yakın zamanlarda tekrarlanan sözcükleri, `readings` olası okumaları gösterir. Bu okumalar aynı modelden gelir. Eksik veya kesilmiş sözleri tahminle tamamlama. Özgün `text` değeri korunur. |
| `voice_pairs` | Conv-TasNet, mono karışım dahil sesi kısa pencerelerde iki kanala ayırır. İki kanalda da konuşma, yeterli enerji ve ayrı metin bulunursa iki dil ve metin adayı döner. Kanal sırası her pencerede değişebilir. Boş liste konuşmaların çakışmadığını kanıtlamaz. |
| `segments[].visual_speaker` | YuNet yüz noktalarını bulur. Ağız hareketi çevresinden belirgin biçimde fazlaysa zaman, kısa süreli iz numarası ve 0–1 ölçeğinde sol, üst, genişlik, yükseklik döner. Birden çok benzer adayda alan boş kalır. İz numarası ile ses numarası bağımsızdır. Oyun animasyonu, dublaj ve kamera hareketi yanıltabilir. |
| `separator_status`, `visual_speaker_status` | ready, run_setup veya model_error. Eksik modeller ana konuşma dökümünü engellemez. |
| `speech_device`, `device_fallback` | Konuşma motorunda cuda, cpu veya unloaded ve varsa CPU’ya geçiş nedeni. |

Kısa akis_transcribe çağrıları, speech modu ve mono sesli tam taramalar da iki kaynak arar. Stereo farkı ayrıca overlaps alanında kalır. Eşleşmeler tahmindir. Ham ses, yüz resmi veya kişi profili üretilip saklanmaz.

## Ses ve altyazı karşılaştırması

İki izin de açıkken aşağıdaki çağrı, ana sesi ve altyazıyı birlikte kontrol eder. İlk yanıttaki `job_id` ile `akis_analysis` çağır. `next_index` boş olana kadar sürdür. İlk bölüm hazır olana kadar bekleme süresi dolabilir. Böyle bir durumda aynı işi aynı sıradan okumaya devam et.

```json
{"mode":"all","detail":"high","language":"tr"}
```

| Alan | Nasıl yorumlanır? |
| --- | --- |
| `separation`, `overlaps` | Ana dökümün yanında kanalların farkından bulunan ek konuşma adayları. Konuşma etkinliği aranır, baskın dil ayrı belirlenir. Yinelenen metinler elenir. `word_score` sözcük puanlarının ortalamasıdır. `uncertain` her zaman açıktır. Sesler aynı merkezdeyse veya kaynak monoysa ayrım bekleme. Boş liste başka bir ses olmadığını kanıtlamaz. |
| `near_audio_end` | Son ifade gerçek sesin veya istenen aralığın sınırına 0,30 saniye kadar yakın. Son sözcük kesilmiş olabilir. |
| `speaker_basis` | `short_voice_match` kısa bir ifadenin önceden duyulmuş bir sese güçlü biçimde benzediği anlamına gelir. Bu yöntem kısa bir parçadan yeni ses numarası oluşturmaz. |
| `caption_source` | `embedded` görünür, seçili gömülü metin altyazısıdır. Gecikme ayarı uygulanır. `ocr` görüntüye basılmış, orta veya alt bölgede açık renkli ve ortalanmış metni okur. Harici altyazı dosyası taranmaz. O anda görünen metin `akis_status` ile okunabilir. `run_setup` için Ses-Kur.cmd çalıştır. `ocr_error` veya `subtitle_error` olursa konuşma dökümünü tek başına değerlendir. |
| `caption_checks` | Her karşılaştırmada zaman, ses metni, okunan altyazı ve karakter benzerliği yer alır. `match` normalleştirilmiş eşleşme, `different` farklı okuma, `partial` eksik veya zayıf OCR eşleşmesidir. Benzerlik doğruluk ölçümü değildir. |
| `suggestions` | Ayrıntılı modda aynı ses daha kısa bağlamla yeniden çözülür. İkinci okumaya altyazı da destek veriyorsa sözcük önerilir. Ham metin ve video değişmez. |

Süslemeli yazı, hızlı altyazı, çeviri ve müzik hatalı sonuç verebilir. Ek sesin hangi karaktere ait olduğunu yalnız zamanına bakarak belirleme. Görüntü işlemeden döküm ve ses ayrıştırma için `mode="speech"` kullan. Ayrıntılı karşılaştırma işlemci süresini artırır.

## Bağlantı denetimi

**0.10.1’e geçerken** güncel MCP ZIP’ini mevcut eklenti klasörüne çıkar, **Codex-Bagla.cmd** çalıştır ve beceriyi yenile. Oynatıcıdaki sunucu otomatik güncellenir. Codex’in başlattığı betik ve beceri ayrı dosyalardır. Eski standart kaydı yeni başlatıcıya geçirmek için aynı yollarda da onay istenebilir.

Videoyu paylaş ve `akis_status` çağır. Yeni sürümde aşağıdaki alanları kontrol edebilirsin.

| Alan | Beklenen değer |
| --- | --- |
| `player_version` ve `mcp_version` | İkisi de `0.10.1` |
| `mcp_source` ve `version_match` | `player` ve `true` |
| `overlap_review` | `true`, çakışan konuşmaları yeniden inceleme desteğini gösterir |
| `audio_shared` | Yalnızca ses paylaşımına izin verdiysen `true` |

Açık sohbet eski sürümü gösterirse önce devam eden taramayı bitir. Codex ayarlarında **MCP sunucuları → akis** anahtarını kapatıp aç. Yeni bir mesajda `akis_status` ile doğrula. Yenilenen bağlantı önceki taramanın kimliğini taşımaz. Video ve ses paylaşım izinleri ayrı çalışır.

Standart ve etkin bir Codex kaydını ayrıca sınamak için eklenti klasöründe `py -3.13 -I -B -u skills/akis-video/fresh.py` çalıştırabilirsin. Bu komut yeni bir bağlantı açar. Açık sohbetin kullandığı süreci ayrıca kontrol et. İki izin de açıksa `--scan --mode all` tam taramayı okur. Çıktı görüntü içerebilir.

## Video bittiğinde

Güncel oynatıcı etkin paylaşım süresince son karede durur. `akis_status` yanıtında `at_end` ve eklentinin `mcp_version` alanlarını kontrol et. Pencereyi ve MCP istemcisini açık bırak. Bitişte zaman belirtmezsen `akis_frame` son çeyrek saniyeden bir kareyi, ses araçları ise istenen uzunluktaki son aralığı kullanır. Videoyu değiştirirsen, oynatıcıyı kapatırsan veya paylaşımı geri alırsan yeni izin gerekir. Eklenti, bağlantı kesildikten sonra geçmiş taramaları geri getirmez.

## Videoyu baştan sona inceleme

Tam tarama için ses kurulumundaki Python ortamını hazırla. Yalnızca görsel incelemede ses iznini kapalı tutabilirsin.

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

**0.8.x ve öncesinden geçiş** · Oynatıcıyı güncelle, [0.10.1 MCP ZIP’ini](https://github.com/hfatih/Starlit-Akis/releases/download/v0.10.1/Starlit-Akis-MCP.zip) mevcut eklenti klasörüne çıkar. **Codex-Bagla.cmd** ile kaydı güncelle. **Ses-Kur.cmd** ile eksik modelleri kur. 0.8.0’dan geçişte yaklaşık 20 MB ek model indirilir. Mevcut dosyalar SHA-256 ile doğrulanır. Kullanıyorsan beceri dosyasını yenile ve Codex’i yeniden başlat.

**0.9.0 ve sonrası** · Akış güncellemesini onayladığında MCP sunucusu aynı MSI veya taşınabilir ZIP ile gelir. Sabit bağlantı betiği her istekte Akis.Update.exe dosyasının değişip değişmediğini kontrol eder. Değiştiğinde içindeki sunucuyu geçici bir klasöre yükler. Paylaşım açıksa akis_status içindeki mcp_source alanı player olur. Yeni Codex kaydı `--require-bundle` kullanır. `standalone` görüyorsan bağlantı komutunu ve oynatıcı yolunu kontrol et. Güncelleme öncesi taramayı bitir. Aktif iş ve geçici paylaşım izni taşınmaz. Oynatıcının kullanıcı verileri, Codex kaydı, yerel Python ortamı ve model klasörü ayrı tutulur. Yeni bir model, bağımlılık veya beceri gerektiğinde ilgili sürüm notunu izle. Oynatıcıyı taşırsan yeni mpv.exe dosyasını Codex-Bagla.cmd üzerine bırak.

Kaldırırken `codex mcp remove akis` komutunu çalıştır. Kopyaladığın `skills\akis-video` klasörünü, MCP klasörünü ve istersen yalnızca yerel analiz ortamını içeren `%LOCALAPPDATA%\Starlit-Akis-MCP\audio-v1` klasörünü sil. Oynatıcının ayarları ayrı tutulur.

## Test

Önce paylaşımı kapat. MCP klasöründen en az 10 saniyelik hareketli bir test videosu ile çalıştır. `--audio` ilk 10 saniyede konuşma olan bir klip ve kurulu modeller gerektirir. Görüntüyü tek başına sınamak için bu bayrağı çıkar.

```powershell
py -3 -I -B .\test_mcp.py --player C:\Akis\mpv.exe --clip C:\Test\konusma.mp4 --audio
```

Son kareye kadar tarama, OCR ve ses testleri için aynı komutta `--audio` yerine `--full` kullan. Geçici profilde bağlantı denemesi sırasında aynı Windows oturumundaki MCP istemcileri test videosunu görebilir. Kişisel içerik kullanma.
