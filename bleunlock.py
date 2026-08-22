import time
import board
import digitalio
from adafruit_ble import BLERadio
from adafruit_ble.advertising.standard import ProvideServicesAdvertisement

# USB HID Klavye Kütüphaneleri
import usb_hid
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode

# --- DONANIM AYARLARI ---
led = digitalio.DigitalInOut(board.LED)
led.direction = digitalio.Direction.OUTPUT

keyboard = Keyboard(usb_hid.devices)
ble = BLERadio()

# --- AYARLAR ---
HEDEF_BT_ADI = "PicoW_Radar_Hedef"  # Algılanacak BLE cihaz adı veya MAC adresi
RSSI_ESIK = -70         # VS Code açılması için yakınlık eşiği
KILIT_RSSI_ESIK = -88   # Bu değerin altı uzaklaştı/çıktı kabul edilir

BOSTAKI_SAYAC_LIMITI = 3  # Arka arkaya kaç taramada cihaz bulunamazsa kilitlensin?

# Durum Değişkenleri
is_unlocked = False
goremedi_sayaci = 0

NUMPAD_MAP = {
    '0': Keycode.KEYPAD_ZERO,  '1': Keycode.KEYPAD_ONE,
    '2': Keycode.KEYPAD_TWO,   '3': Keycode.KEYPAD_THREE,
    '4': Keycode.KEYPAD_FOUR,  '5': Keycode.KEYPAD_FIVE,
    '6': Keycode.KEYPAD_SIX,   '7': Keycode.KEYPAD_SEVEN,
    '8': Keycode.KEYPAD_EIGHT, '9': Keycode.KEYPAD_NINE
}

# --- LED EFEKT FONKSİYONLARI ---
def led_hizli_cakar(tekrar=4, hiz=0.08):
    """Cihaz algılandığında veya kilit açılırken çalışır."""
    for _ in range(tekrar):
        led.value = True
        time.sleep(hiz)
        led.value = False
        time.sleep(hiz)

def led_uzun_uyari(sure=1.5):
    """Kilitlenme anında sabit yanar."""
    led.value = True
    time.sleep(sure)
    led.value = False

def alt_code_yaz(metin):
    for krk in metin:
        ascii_val = str(ord(krk)).zfill(4)
        keyboard.press(Keycode.LEFT_ALT)
        time.sleep(0.005)
        for rakam in ascii_val:
            keyboard.press(NUMPAD_MAP[rakam])
            time.sleep(0.005)
            keyboard.release(NUMPAD_MAP[rakam])
            time.sleep(0.005)
        keyboard.release(Keycode.LEFT_ALT)
        time.sleep(0.01)

def vscode_ac():
    print("🚀 Cihaz yakınlaştı: VS Code açılıyor...")
    led_hizli_cakar(tekrar=5, hiz=0.06)  # Başarı çakarı
    
    keyboard.press(Keycode.WINDOWS, Keycode.R)
    time.sleep(0.15)
    keyboard.release_all()
    time.sleep(0.6)
    
    alt_code_yaz("code")
    time.sleep(0.1)
    
    keyboard.press(Keycode.ENTER)
    time.sleep(0.1)
    keyboard.release_all()

def bilgisayari_kilitle():
    print("🔒 Cihaz uzaklaştı: Windows kilitleniyor (Win + L)...")
    led_uzun_uyari(sure=1.5)  # Kilit uyarısı
    
    keyboard.press(Keycode.WINDOWS, Keycode.L)
    time.sleep(0.15)
    keyboard.release_all()

print("📡 Bluetooth varlık/kilit sistemi aktif. Tarama başlatıldı.")

# --- ANA DÖNGÜ ---
while True:
    cihaz_bulundu = False
    guncel_rssi = -999
    
    # Tarama yapılırken LED bir kez hafifçe göz kırpar (Standby efekti)
    led.value = True
    time.sleep(0.1)
    led.value = False

    try:
        # 2 saniyelik BLE taraması
        for entry in ble.start_scan(ProvideServicesAdvertisement, timeout=2.0):
            cihaz_adi = entry.complete_name or ""
            
            if (HEDEF_BT_ADI.lower() in cihaz_adi.lower() or entry.address == HEDEF_BT_ADI):
                cihaz_bulundu = True
                guncel_rssi = entry.rssi
                break

        ble.stop_scan()
        
    except Exception as e:
        print("Tarama hatası:", e)
        ble.stop_scan()

    # --- MANTIKSAL KARAR MEKANİZMASI ---
    if cihaz_bulundu and guncel_rssi > RSSI_ESIK:
        goremedi_sayaci = 0
        
        if not is_unlocked:
            vscode_ac()
            is_unlocked = True
            
    elif not cihaz_bulundu or guncel_rssi < KILIT_RSSI_ESIK:
        if is_unlocked:
            goremedi_sayaci += 1
            print(f"⚠️ Cihaz sinyali kayıp/zayıf. Sayaç: {goremedi_sayaci}/{BOSTAKI_SAYAC_LIMITI}")
            
            if goremedi_sayaci >= BOSTAKI_SAYAC_LIMITI:
                bilgisayari_kilitle()
                is_unlocked = False
                goremedi_sayaci = 0

    time.sleep(2.5)