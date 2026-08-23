# main.py — MicroPython, Raspberry Pi Pico W
import bluetooth, time
from machine import Pin
import usb.device
from usb.device.keyboard import KeyboardInterface, KeyCode

# ==================== AYARLAR ====================
def load_env_value(key):
    try:
        with open(".env", "r") as env_file:
            for line in env_file:
                line = line.strip()
                if line.startswith(key + "="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""

TARGET_MAC = bytes.fromhex(load_env_value("TARGET_MAC"))
PC_PASSWORD = load_env_value("PC_PASSWORD")

# RSSI esikleri
NEAR_RSSI = -45
UNLOCK_NEAR_RSSI = -65
LOCK_RSSI = -80
FAR_RSSI = -80

# Tum modlar icin ortak sinyal sayisi, modlara ozel sabit kalma suresi
CONFIRM_COUNT = 3
VSCODE_CONFIRM_MS = 2500
UNLOCK_CONFIRM_MS = 1000
LOCK_CONFIRM_MS = 2000
NOT_SEEN_TIMEOUT_MS = 6000

# LED ayarlari
RSSI_SMOOTHING_DIVISOR = 3
BLINK_ON_MS = 100
BLINK_MAX_OFF_MS = 1500
BLINK_MIN_OFF_MS = 200
STARTUP_LED_INTERVAL_MS = 2000
LOCK_LED_ON_MS = 3000
LOCK_LED_OFF_MS = 3000
LED_LOOP_INTERVAL_MS = 100
LED_SPEED_STEP_MS = 50

# Klavye ve zamanlama ayarlari
LOCK_COOLDOWN_MS = 5000
UNLOCK_WAIT_MS = 5000
USB_STARTUP_WAIT_S = 3
KEY_HOLD_MS = 40
KEY_RELEASE_MS = 20
PASSWORD_CHAR_DELAY_MS = 30
PASSWORD_SCREEN_WAIT_MS = 1000
TEXT_CHAR_DELAY_MS = 30
ENTER_HOLD_MS = 80
WIN_KEY_HOLD_MS = 120
RUN_DIALOG_WAIT_MS = 600
VSCODE_BEFORE_ENTER_MS = 150
MAIN_LOOP_INTERVAL_MS = 200
MODE_UNLOCKED = "UNLOCKED"
MODE_LOCKED = "LOCKED"

# ==================== LED DURUMLARI ====================
led = Pin("LED", Pin.OUT)
last_rssi = None
device_seen = False
led_mode = "STARTUP"
led_interval_ms = STARTUP_LED_INTERVAL_MS
led_output = 0
led_next_toggle_ms = 0
led_reported = None

def set_led(value):
    global led_reported
    led.value(value)
    if value != led_reported:
        led_reported = value
        print("[LED] %s" % ("ON" if value else "OFF"))

def update_led(now_ms):
    global led_mode, led_interval_ms, led_output, led_next_toggle_ms
    near_limit = UNLOCK_NEAR_RSSI if pc_mode == MODE_LOCKED else NEAR_RSSI

    if not device_seen:
        mode = "STARTUP"
        interval_ms = STARTUP_LED_INTERVAL_MS
    elif last_rssi is None or last_rssi <= FAR_RSSI:
        mode = "OFF"
        interval_ms = 0
    elif last_rssi >= near_limit:
        mode = "ON"
        interval_ms = 0
    else:
        mode = "BLINK"
        distance = last_rssi - FAR_RSSI
        interval_ms = BLINK_MAX_OFF_MS - (
            distance * (BLINK_MAX_OFF_MS - BLINK_MIN_OFF_MS)
            // (near_limit - FAR_RSSI)
        )
        interval_ms = max(
            BLINK_MIN_OFF_MS,
            min(
                BLINK_MAX_OFF_MS,
                (interval_ms // LED_SPEED_STEP_MS) * LED_SPEED_STEP_MS,
            ),
        )

    if mode != led_mode:
        led_mode = mode
        led_interval_ms = interval_ms
        led_output = 0 if mode == "OFF" else 1
        set_led(led_output)
        next_interval_ms = BLINK_ON_MS if mode == "BLINK" else interval_ms
        led_next_toggle_ms = time.ticks_add(now_ms, next_interval_ms)
        return

    if mode == "BLINK":
        interval_change = interval_ms - led_interval_ms
        if interval_change > LED_SPEED_STEP_MS:
            interval_change = LED_SPEED_STEP_MS
        elif interval_change < -LED_SPEED_STEP_MS:
            interval_change = -LED_SPEED_STEP_MS
        led_interval_ms += interval_change

    if mode in ("STARTUP", "BLINK") and time.ticks_diff(now_ms, led_next_toggle_ms) >= 0:
        led_output = 0 if led_output else 1
        set_led(led_output)
        if mode == "BLINK":
            next_interval_ms = BLINK_ON_MS if led_output else interval_ms
        else:
            next_interval_ms = interval_ms
        led_next_toggle_ms = time.ticks_add(now_ms, next_interval_ms)

def wait_with_led(duration_ms):
    start_ms = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start_ms) < duration_ms:
        elapsed_ms = time.ticks_diff(time.ticks_ms(), start_ms)
        cycle_ms = LOCK_LED_ON_MS + LOCK_LED_OFF_MS
        set_led(1 if (elapsed_ms % cycle_ms) < LOCK_LED_ON_MS else 0)
        time.sleep_ms(LED_LOOP_INTERVAL_MS)
    set_led(0)

# ==================== USB HID ====================
print("[USB] Baslatiliyor...")
kb = KeyboardInterface()
usb.device.get().init(kb, builtin_driver=True)

time.sleep(USB_STARTUP_WAIT_S)
print("[USB] Hazir.")

def send_combo(keys, hold_ms=KEY_HOLD_MS):
    try:
        kb.send_keys(keys)
        time.sleep_ms(hold_ms)
        kb.send_keys([])
        time.sleep_ms(KEY_RELEASE_MS)
    except Exception as e:
        print("[HATA]", e)

def send_text(text, char_delay_ms=TEXT_CHAR_DELAY_MS):
    digit_keys = {
        "0": 39, "1": 30,
        "2": 31, "3": 32,
        "4": 33, "5": 34,
        "6": 35, "7": 36,
        "8": 37, "9": 38,
    }
    shifted_symbols = {
        "!": "1", "@": "2", "#": "3", "$": "4", "%": "5",
        "^": "6", "&": "7", "*": "8", "(": "9", ")": "0",
    }
    for char in text:
        if char == " ":
            send_combo([KeyCode.SPACE])
            time.sleep_ms(char_delay_ms)
            continue

        if char in shifted_symbols:
            key = digit_keys[shifted_symbols[char]]
            send_combo([KeyCode.LEFT_SHIFT, key])
        elif char.isdigit():
            send_combo([digit_keys[char]])
        else:
            key = getattr(KeyCode, char.upper())
            if char.isupper():
                send_combo([KeyCode.LEFT_SHIFT, key])
            else:
                send_combo([key])
        time.sleep_ms(char_delay_ms)

def lock_pc():
    global pc_mode, presence_active, near_since_ms, far_since_ms
    print("[AKSIYON] Win+L -> Kilitleniyor")
    send_combo([KeyCode.LEFT_UI, KeyCode.L])
    pc_mode = MODE_LOCKED
    presence_active = False
    near_since_ms = None
    far_since_ms = None
    print("[DURUM] PC kilitlendi. Yaklasinca sifre gonderilecek.")

def unlock_pc():
    global pc_mode
    if not PC_PASSWORD:
        print("[HATA] .env icinde PC_PASSWORD bulunamadi.")
        return False
    print("[AKSIYON] PC kilidi aciliyor")
    send_combo([KeyCode.SPACE])
    print("[GECIKME] Space basildi, kilit ekrani bekleniyor...")
    time.sleep_ms(PASSWORD_SCREEN_WAIT_MS)
    send_text(PC_PASSWORD, char_delay_ms=PASSWORD_CHAR_DELAY_MS)
    send_combo([KeyCode.ENTER], hold_ms=ENTER_HOLD_MS)
    pc_mode = MODE_UNLOCKED
    print("[GECIKME] Sifre gonderildi, 15 saniye bekleniyor...")
    time.sleep_ms(UNLOCK_WAIT_MS)
    print("[DURUM] Kilit acma beklemesi tamamlandi.")
    return True

def open_vscode():
    print("[AKSIYON] VSCode aciliyor")
    send_combo([KeyCode.LEFT_UI, KeyCode.R], hold_ms=WIN_KEY_HOLD_MS)
    time.sleep_ms(RUN_DIALOG_WAIT_MS)
    send_text("code")
    time.sleep_ms(VSCODE_BEFORE_ENTER_MS)
    send_combo([KeyCode.ENTER], hold_ms=ENTER_HOLD_MS)

# ==================== BLE TARAMA ====================
ble = bluetooth.BLE()
ble.active(True)
last_seen_ms = time.ticks_ms()
near_streak = far_streak = 0
state = "FAR"
pending_action = None
pc_mode = MODE_UNLOCKED
presence_active = False
action_in_progress = False
near_since_ms = None
far_since_ms = None

def bt_irq(event, data):
    global last_seen_ms, near_streak, far_streak, state, pending_action
    global last_rssi, device_seen, presence_active, near_since_ms, far_since_ms
    if event == 5:
        addr_type, addr, adv_type, rssi, adv_data = data
        if bytes(addr) != TARGET_MAC:
            return
        last_seen_ms = time.ticks_ms()
        device_seen = True
        if last_rssi is None:
            last_rssi = rssi
        else:
            last_rssi = (
                (last_rssi * (RSSI_SMOOTHING_DIVISOR - 1)) + rssi
            ) // RSSI_SMOOTHING_DIVISOR

        now_ms = time.ticks_ms()
        near_limit = UNLOCK_NEAR_RSSI if pc_mode == MODE_LOCKED else NEAR_RSSI
        if last_rssi >= near_limit:
            near_streak += 1
            far_streak = 0
            far_since_ms = None
            if near_since_ms is None:
                near_since_ms = now_ms
        elif last_rssi <= LOCK_RSSI:
            far_streak += 1
            near_streak = 0
            near_since_ms = None
            if far_since_ms is None:
                far_since_ms = now_ms
        else:
            near_streak = far_streak = 0
            near_since_ms = None
            far_since_ms = None
            
        print("[LOG] RSSI_ORT=%d near_limit=%d lock_limit=%d state=%s near=%d far=%d" % (last_rssi, near_limit, LOCK_RSSI, state, near_streak, far_streak))

        if last_rssi >= LOCK_RSSI:
            presence_active = True

        if action_in_progress:
            return

        near_confirm_ms = (
            UNLOCK_CONFIRM_MS if pc_mode == MODE_LOCKED else VSCODE_CONFIRM_MS
        )
        near_confirmed = (
            near_since_ms is not None
            and time.ticks_diff(now_ms, near_since_ms) >= near_confirm_ms
            and near_streak >= CONFIRM_COUNT
        )
        far_confirmed = (
            far_since_ms is not None
            and time.ticks_diff(now_ms, far_since_ms) >= LOCK_CONFIRM_MS
            and far_streak >= CONFIRM_COUNT
        )
        
        if state == "FAR" and near_confirmed:
            state = "NEAR"
            pending_action = "UNLOCK" if pc_mode == MODE_LOCKED else "OPEN_VSCODE"
        elif presence_active and far_confirmed:
            state = "FAR"
            pending_action = "LOCK"

ble.irq(bt_irq)
ble.gap_scan(0, 30000, 30000, True)

# ==================== ANA DONGU ====================
lock_cooldown_until = 0

try:
    while True:
        time.sleep_ms(MAIN_LOOP_INTERVAL_MS)
        update_led(time.ticks_ms())
        
        if device_seen and time.ticks_diff(time.ticks_ms(), last_seen_ms) > NOT_SEEN_TIMEOUT_MS:
            last_rssi = None
            if presence_active:
                state = "FAR"
                pending_action = "LOCK"
            
        if pending_action == "LOCK":
            pending_action = None
            action_in_progress = True
            lock_pc()
            action_in_progress = False
            lock_cooldown_until = time.ticks_add(time.ticks_ms(), LOCK_COOLDOWN_MS)
            
        elif pending_action == "OPEN_VSCODE":
            pending_action = None
            if state == "NEAR":
                action_in_progress = True
                try:
                    open_vscode()
                except Exception as error:
                    print("[HATA] VSCode acilamadi: %s" % error)
                action_in_progress = False
                print("[DURUM] VSCode sonucu bagimsiz, uzaklasinca PC kilitlenecek.")

        elif pending_action == "UNLOCK":
            pending_action = None
            if state == "NEAR":
                action_in_progress = True
                if unlock_pc():
                    print("[GECIKME] PC acildi, dongu 5 saniye bekliyor...")
                    time.sleep_ms(UNLOCK_WAIT_MS)
                    state = "FAR"
                    near_streak = 0
                    far_streak = 0
                    near_since_ms = None
                    far_since_ms = None
                    print("[DURUM] Baslangic moduna donuldu.")
                action_in_progress = False

except KeyboardInterrupt:
    ble.gap_scan(None)
    ble.irq(None)
    set_led(0)
    print("[SISTEM] Durduruldu. REPL serbest.")