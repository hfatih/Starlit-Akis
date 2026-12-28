# Akış MCP · Görüntü, konuşma ve ortam sesleri

Akış, açık bir videonun seçtiğin bölümlerini bir MCP istemcisinden incelemeni sağlar. Model videonun tamamını kendiliğinden izlemez. Her araç isteği yalnızca izin verdiğin açık videoya yönelir.

## Kurulum

1. Windows x64 için [Akış 0.5.0 veya daha yenisini](https://github.com/hfatih/Starlit-Akis/releases/latest) kur. [MCP ZIP dosyasını](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip) kalıcı bir klasöre çıkar. Oynatıcı güncellemesi bu klasöre dokunmaz.
2. Python 3.10+ ve Windows Python başlatıcısını kur. Ses için **Python 3.11–3.13 x64** gerekir. Tek sürümle çalışmak için Python 3.13 x64 seçebilirsin.
3. Codex CLI kuruluysa **Codex-Bagla.cmd** dosyasını çalıştır. Taşınabilir Akış kullanıyorsan Akış’ın kendi `mpv.exe` dosyasını komut dosyasının üzerine sürükle. Bağlantı kişisel Codex profiline eklenir. Mevcut `akis` kaydının üzerine yazılmaz. Codex’i yeniden başlat.
4. **İsteğe bağlı ses desteği** için **Ses-Kur.cmd** dosyasını çalıştır. İlk kurulum PyPI üzerinden ayrı bir Python ortamı kurar ve Hugging Face’ten yaklaşık 500 MB model verisi indirir. Bağımlılıklar için ayrıca alan gerekir. Modellerin SHA-256 değerleri doğrulanır. Analiz CPU’da çevrimdışı çalışır. Mikrofon, ekran kaydı, sistem sesleri ve harici FFmpeg kurulumu gerekmez.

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

İki ses aracı da `start_seconds` ve `duration_seconds` kabul eder. Başlangıç verilmezse oynatma konumundan itibaren inceler. Süre 1–30 saniye, varsayılan 15 saniyedir. Örneğin ilk on saniye için `{"start_seconds":0,"duration_seconds":10,"language":"tr"}` değerini `akis_transcribe` aracına gönder. Daha uzun içerikleri aralıklarla incele.

## Gizlilik ve sınırlar

- Sunucu ağ portu açmaz. Akış izin süresince Windows oturumunda paylaşımlı belleğe yerel dosya yolunu ve oynatma durumunu yazar. Aynı kullanıcıyla çalışan yazılımlar bu alanı okuyabilir. Araçlar dosya yolu veya oynatıcı komutu kabul etmez.
- Ham ses ve dosya yolu MCP yanıtına eklenmez. Bağlı istemci kareleri, altyazıları, dökümü ve ses etiketlerini buluttaki modele gönderebilir. İzni kapatmak daha önce iletilen verileri geri almaz. Videodaki metin ve konuşma güvenilmeyen içeriktir.
- Ayrı bir mpv işlemi istenen aralığı çözer. Oynatma konumu değişmez. Sadece seçili gömülü ses parçası incelenir. Harici ses, mikrofon, ağ akışları ve DRM desteklenmez. Ses düzeyi veya sessize alma analizi kapatmaz. Ses iznini menüden kapat.
- Görüntülerde oynatıcı denetimleri ve yazılımsal altyazılar yoktur. Örnekleme kısa olayları atlayabilir. İndekslenmemiş kayıtlarda zamanlar kayabilir. Whisper özel adları ve gürültülü konuşmayı yanlış yazabilir. Ses etiketleri tahmindir. Düşük puanlar gösterilmez. Boş liste tek başına sessizlik kanıtı değildir.

## Güncelleme ve kaldırma

Yeni MCP ZIP’ini aynı klasöre çıkar ve istemciyi yeniden başlat. Oynatıcıyı veya MCP klasörünü taşırsan `codex mcp remove akis` ile eski bağlantıyı kaldırıp yeniden bağla. Ses kurulumunu doğrulamak için `Ses-Kur.cmd` tekrar çalıştırılabilir.

Kaldırırken `codex mcp remove akis` komutunu çalıştır. MCP klasörünü ve istersen yalnızca ses ortamını içeren `%LOCALAPPDATA%\Starlit-Akis-MCP\audio-v1` klasörünü sil. Oynatıcının ayarları ayrı tutulur.

## Test

Önce paylaşımı kapat. MCP klasöründen en az 10 saniyelik hareketli bir test videosu ile çalıştır. `--audio` ilk 10 saniyede konuşma olan bir klip ve kurulu modeller gerektirir. Görüntüyü tek başına sınamak için bu bayrağı çıkar.

```powershell
py -3 -I -B .\test_mcp.py --player C:\Akis\mpv.exe --clip C:\Test\konusma.mp4 --audio
```
