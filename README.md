# BLE Finder

Raspberry Pi Pico W kullanarak belirli bir Bluetooth cihazının RSSI sinyalini izleyen, cihazın yakınlığına göre bilgisayarı kilitleyen ve tekrar yaklaşıldığında USB HID klavye üzerinden kilidi açan MicroPython projesi.

Proje ayrıca bilgisayarda çalışan basit bir Tkinter uygulamasıyla Pico'dan gelen seri logları REPL açmadan canlı olarak gösterir.

> **Güvenlik uyarısı:** PC parolası Pico'ya yüklenen `.env` dosyasında düz metin olarak tutulur ve USB HID üzerinden bilgisayara yazılır. `.env` dosyasını GitHub'a yüklemeyin ve parolanızı herkese açık bir depoya göndermeyin.

## Özellikler

- Raspberry Pi Pico W üzerinde BLE taraması
- Belirli MAC adresine göre hedef cihaz filtreleme
- Ani RSSI değişimlerini azaltmak için yumuşatılmış ortalama
- Yakınlık durumuna göre üç farklı LED davranışı:
  - Başlangıçta 2 saniye yanık, 2 saniye sönük
  - Yakınken sabit yanık
  - Orta mesafede kısa flaşlar; yaklaştıkça flaşlar sıklaşır
  - Uzakken sönük
- Yakınlaşınca Windows + R ile VSCode açma
- Uzaklaşınca Windows + L ile bilgisayarı kilitleme
- Kilitliyken tekrar yaklaşınca Space, parola ve Enter göndererek kilidi açma
- Kilit açıldıktan sonra normal masaüstüne dönme
- `log_viewer.py` ile canlı seri log görüntüleme
- Görüntüleyicide programı durdurma ve `Ctrl+D` ile yeniden başlatma

## Çalışma Mantığı

Sistem iki ana bilgisayar moduyla çalışır:

- `UNLOCKED`: Bilgisayar normal kullanım modundadır. Hedef cihaz yeterince yaklaşırsa VSCode açılır.
- `LOCKED`: Bilgisayar kilitlidir. Hedef cihaz yaklaşırsa Space basılır, ekranın hazırlanması beklenir, parola yazılır ve Enter gönderilir.

Cihaz daha önce aktif olarak algılanmışsa ve RSSI uzaklaşma eşiğinin altına düşerse veya cihaz belirlenen süre boyunca görülmezse bilgisayar kilitlenir.

```mermaid
stateDiagram-v2
    [*] --> UNLOCKED
    UNLOCKED --> NEAR : yakinlik dogrulandi
    NEAR --> UNLOCKED : VSCode acildi
    NEAR --> LOCKED : cihaz uzaklasti
    LOCKED --> NEAR : yakinlik dogrulandi
    NEAR --> UNLOCKED : Space + parola + Enter
```

## Proje Dosyaları

| Dosya | Açıklama |
|---|---|
| `main.py` | Pico W üzerinde çalışan ana MicroPython programı. BLE taraması, RSSI hesaplama, LED kontrolü, kilitleme ve USB HID işlemleri burada bulunur. |
| `log_viewer.py` | Windows üzerinde çalışan Tkinter seri log görüntüleyicisi. Pico'nun COM portunu dinler ve logları canlı gösterir. |
| `blfinder.py` | Bilgisayarın Bluetooth adaptörüyle cihaz adı ve RSSI yön bilgisi gösteren alternatif deneysel arayüz. |
| `cihazfnrd.py` | Çevredeki Bluetooth cihazlarını ve adreslerini listeleyen yardımcı tarayıcı. |
| `bleunlock.py` | CircuitPython/Adafruit HID yaklaşımı için alternatif uygulama. `main.py` ile aynı çalışma ortamını kullanmaz. |

## Gereksinimler

### Pico W

- Raspberry Pi Pico W
- BLE destekli MicroPython firmware
- USB HID destekli MicroPython firmware veya build
- Hedef Bluetooth cihazı
- Pico'nun dahili LED'i

`main.py` şu Pico modüllerini kullanır:

```python
bluetooth
machine
usb.device
usb.device.keyboard
```

Bu modüller bilgisayardaki standart Python ortamında bulunmadığından VS Code/Pylance tarafından çözümlenemeyebilir. Bu uyarılar Pico üzerinde çalışmayı tek başına engellemez.

### Windows bilgisayar

- Python 3.10 veya üzeri
- `pyserial`
- Windows'ta Pico'nun USB seri COM portu
- Hedef bilgisayarda oturum açma parolası

Seri görüntüleyiciyi çalıştırmak için `pyserial` kurulumu:

```powershell
python -m pip install pyserial
```

`mpremote` yalnızca Pico'ya dosya yüklemek için gereklidir:

```powershell
python -m pip install mpremote
```

## Kurulum

### 0. MicroPython ve `lib` kurulumu

#### MicroPython firmware kurulumu

1. Raspberry Pi'nin resmi MicroPython indirme sayfasından **Raspberry Pi Pico W** firmware dosyasını indir.
2. Pico üzerindeki `BOOTSEL` düğmesine basılı tutarak USB kablosunu tak.
3. Bilgisayarda açılan `RPI-RP2` sürücüsüne `.uf2` firmware dosyasını kopyala.
4. Pico yeniden başladıktan sonra USB seri portunun oluşmasını bekle.

Bu proje `main.py` içinde şu modülleri kullanır:

- `machine`: LED GPIO kontrolü için
- `bluetooth`: BLE taraması için
- `usb.device` ve `usb.device.keyboard`: USB HID klavye için

`machine` ve `bluetooth` standart MicroPython bileşenleridir. `usb.device` ve `usb.device.keyboard` ise kullandığın MicroPython firmware/build içinde bulunmalıdır. Standart firmware bu modülleri içermiyorsa proje çalışırken `ImportError` alırsın; USB HID destekli uyumlu bir MicroPython build kullanmalısın.

Firmware yüklemek Pico'daki dosyaları siler. Firmware işleminden sonra `main.py`, `.env` ve varsa `lib/` klasörünü yeniden yükle.

#### `lib/` klasörü ve harici kütüphaneler

Bu sürümde `main.py` için zorunlu harici Python paketi bulunmamaktadır; temel modüller firmware tarafından sağlanır. Yine de ek kütüphaneler kullanacaksan dosyaları Pico'nun kök dizinindeki `lib/` klasörüne koy:

```text
blefinder/
├── main.py
├── .env
└── lib/
  └── kutuphane.py
```

Bilgisayardaki `lib/` klasörünü Pico'ya aktarmak için:

```powershell
mpremote connect COM11 fs cp -r lib :lib
```

Kütüphane dosyası bir paket klasörüyse klasör yapısını koru. Yüklemeden önce Pico'daki `lib/` klasörünü kontrol etmek için:

```powershell
mpremote connect COM11 fs ls
```

`mpremote` bir kütüphane yöneticisi değildir; kullandığın kütüphanenin MicroPython uyumlu `.py` veya `.mpy` dosyalarını ayrıca edinmen gerekir.

### 1. Hedef MAC adresini `.env` dosyasına yaz

`.env` içindeki MAC adresini hedef cihazın gerçek BLE adresiyle değiştir:

```text
TARGET_MAC=d0622c10178e
```

Adres biçimi iki karakterli hexadecimal blokların arasındaki ayraçlar olmadan yazılmalıdır.

Hedef adresi bulmak için yardımcı tarayıcıyı çalıştırabilirsin:

```powershell
python cihazfnrd.py
```

### 2. Parolayı `.env` dosyasına yaz

`.env.example` dosyasını `.env` adıyla kopyala ve yalnızca parola satırını düzenle:

```powershell
Copy-Item .env.example .env
```

`.env` içeriği şu biçimde olmalıdır:

```text
TARGET_MAC=d0622c10178e
PC_PASSWORD=KendiParolan
```

Parolanın başına veya sonuna istemeden boşluk ekleme. RSSI ve zaman ayarları hâlâ `main.py` dosyasının üst bölümündedir.

### 3. Pico'ya yükle

Pico'nun gerçek COM portunu bul. Windows'ta genellikle `USB Seri Cihaz` açıklamasıyla görünür; Bluetooth COM portlarıyla karıştırma.

Örnek:

```powershell
mpremote connect COM11 fs cp main.py :main.py
mpremote connect COM11 fs cp .env :.env
```

Hem `main.py` hem `.env` yüklendikten sonra Pico'yu resetle. `main.py` açılışta `.env` dosyasını okuyacaktır.

## Ayarlar

Tüm zaman ve eşik ayarları dosyanın üst kısmında tutulur.

| Ayar | Varsayılan | Anlamı |
|---|---:|---|
| `NEAR_RSSI` | `-55` | Normal modda VSCode açma ve yakın LED eşiği |
| `UNLOCK_NEAR_RSSI` | `-65` | Kilitli modda parola gönderme eşiği |
| `LOCK_RSSI` | `-75` | Cihazın uzaklaştığını doğrulama eşiği |
| `FAR_RSSI` | `-80` | LED'in tamamen sönük kalacağı RSSI sınırı |
| `CONFIRM_COUNT` | `3` | Tüm kararlar için gereken ortak ardışık sinyal sayısı |
| `VSCODE_CONFIRM_MS` | `2500` | VSCode açmadan önce yakınlığın korunması gereken süre |
| `UNLOCK_CONFIRM_MS` | `2500` | Kilidi açmadan önce yakınlığın korunması gereken süre |
| `LOCK_CONFIRM_MS` | `4000` | PC'yi kilitlemeden önce uzaklığın korunması gereken süre |
| `RSSI_SMOOTHING_DIVISOR` | `3` | RSSI yumuşatma miktarı. Büyük değer daha kararlı, daha yavaş tepki verir |
| `NOT_SEEN_TIMEOUT_MS` | `6000` | Hedefin görülmemesinden sonra uzak kabul edilme süresi |
| `LOCK_COOLDOWN_MS` | `5000` | Kilitleme sonrasında kullanılan soğuma süresi |
| `PASSWORD_SCREEN_WAIT_MS` | `1000` | Space sonrası parola ekranı bekleme süresi |
| `PASSWORD_CHAR_DELAY_MS` | `30` | Parola karakterleri arasındaki bekleme |
| `UNLOCK_WAIT_MS` | `5000` | Parola ve Enter sonrası bekleme |
| `BLINK_ON_MS` | `100` | Orta mesafede LED'in yanık kalma süresi |
| `BLINK_MIN_OFF_MS` | `200` | Yakın orta mesafede minimum sönük kalma süresi |
| `BLINK_MAX_OFF_MS` | `1500` | Uzak orta mesafede maksimum sönük kalma süresi |
| `STARTUP_LED_INTERVAL_MS` | `2000` | Başlangıç LED yanık/sönük aralığı |
| `LOCK_LED_ON_MS` | `3000` | Kilit bekleme deseninde yanık kalma süresi |
| `LOCK_LED_OFF_MS` | `3000` | Kilit bekleme deseninde sönük kalma süresi |
| `KEY_HOLD_MS` | `40` | Genel tuş basılı tutma süresi |
| `KEY_RELEASE_MS` | `20` | Tuş bırakıldıktan sonraki bekleme |
| `ENTER_HOLD_MS` | `80` | Enter basılı tutma süresi |
| `USB_STARTUP_WAIT_S` | `3` | USB HID başlatıldıktan sonraki bekleme |
| `RUN_DIALOG_WAIT_MS` | `600` | Windows + R sonrası bekleme |
| `VSCODE_BEFORE_ENTER_MS` | `150` | `code` yazıldıktan sonra Enter öncesi bekleme |
| `MAIN_LOOP_INTERVAL_MS` | `200` | Ana kontrol döngüsü aralığı |

RSSI değerleri ortam, cihaz yönü, duvarlar ve Bluetooth verici gücüne göre değişir. Önce seri loglarda `RSSI_ORT` değerlerini gözlemle, sonra eşikleri kendi ortamına göre ayarla.

## Canlı Log Görüntüleme

REPL kullanmadan Pico loglarını görmek için:

```powershell
python log_viewer.py
```

Uygulamada:

1. `USB Seri Cihaz` olan COM portunu seç.
2. `Baglan` düğmesine bas.
3. `[LOG]`, `[AKSIYON]`, `[DURUM]` ve `[HATA]` satırlarını canlı izle.
4. Pico'daki `main.py` döngüsünü durdurmak için `Durdur` düğmesine bas.
5. Tekrar çalıştırmak için aynı düğmede görünen `Baslat` seçeneğini kullan.

Bluetooth tarafından oluşturulan sanal COM portları genellikle doğru port değildir. Port seçimi hatalıysa `ClearCommError` veya `PermissionError(13)` görülebilir.

## Sorun Giderme

### Pico log gönderiyor ama LED beklenen şekilde çalışmıyor

- Güncel `main.py` dosyasını Pico'ya yüklediğini kontrol et.
- `RSSI_ORT` değerlerinin hangi aralıkta olduğunu incele.
- `NEAR_RSSI`, `LOCK_RSSI` ve `FAR_RSSI` değerlerini ortamına göre ayarla.
- Pico'yu yükleme sonrasında resetle.

### Bilgisayar kilitlenmiyor

- Hedef cihazın sinyali önce `LOCK_RSSI` seviyesinin üstünde görülmüş olmalı.
- Uzaklaşma için `CONFIRM_COUNT` kadar ardışık doğrulama gerekir.
- Cihaz hiç görünmüyorsa `NOT_SEEN_TIMEOUT_MS` dolmalıdır.
- `Win + L` eyleminin USB HID tarafından algılandığını kontrol et.

### Parola eksik veya yanlış yazılıyor

- `PC_PASSWORD` başında veya sonunda boşluk olmadığından emin ol.
- `PASSWORD_SCREEN_WAIT_MS` değerini artır.
- `PASSWORD_CHAR_DELAY_MS` değerini artır; örneğin `50` veya `100`.
- Windows klavye düzeninin Pico'nun gönderdiği HID tuşlarıyla uyumlu olduğunu kontrol et.
- Özel karakterlerde ve Türkçe karakterlerde sınırlamalar olabilir.

### Kilit açılıyor ama masaüstü görünmüyor

- `PASSWORD_SCREEN_WAIT_MS` değerini artır.
- Windows kilit ekranının hazır olması için kısa bir süre bekle.

### Log viewer bağlantı hatası veriyor

- Thonny, Arduino IDE, VS Code seri monitörü veya başka bir COM programını kapat.
- Bluetooth COM portu yerine Pico'nun `USB Seri Cihaz` portunu seç.
- Pico'yu çıkarıp tekrar tak ve port listesini yenile.
- `log_viewer.py`yi açmadan önce Pico'nun REPL bağlantısını başka bir programın kullanmadığından emin ol.

## Kullanım Notları

- RSSI doğrudan metre cinsinden mesafe değildir; eşikleri deneyerek belirlemek gerekir.
- USB HID, Pico'yu gerçek bir klavye gibi gösterir. Yanlış eşik ayarı bilgisayara istenmeyen tuşlar gönderebilir.
- Parola gönderme, bilgisayarın kilit ekranı ve klavye düzeni hazır olduğunda çalışır.
- İlk testleri bilgisayar kilitli değilken ve kolayca erişebileceğin bir ortamda yap.
- Güvenlik açısından fiziksel erişimi olan biri Pico'daki parolayı okuyabilir.
- Programı manuel durdurduktan sonra yeniden çalıştırmak için REPL'de `Ctrl+D` veya Pico reseti kullanılabilir.

## Lisans

Bu proje için ayrı bir lisans dosyası bulunmamaktadır. Kullanım ve paylaşım koşullarını proje sahibi belirler.
