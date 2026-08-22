# main.py — MicroPython, Raspberry Pi Pico W
import bluetooth, time
import usb.device
from usb.device.keyboard import KeyboardInterface, KeyCode

# ==================== AYARLAR ====================
TARGET_MAC = bytes.fromhex("d0622c10178e")
NEAR_RSSI = -55
FAR_RSSI = -80
CONFIRM_COUNT = 3
NOT_SEEN_TIMEOUT_MS = 6000
LOCK_COOLDOWN_MS = 15000  # 15 saniye soğuma süresi

# ==================== USB HID ====================
print("[USB] Baslatiliyor...")
kb = KeyboardInterface()
usb.device.get().init(kb, builtin_driver=True)

time.sleep(3)
print("[USB] Hazir.")

def send_combo(keys, hold_ms=80):
    try:
        kb.send_keys(keys)
        time.sleep_ms(hold_ms)
        kb.send_keys([])
        time.sleep_ms(20)
    except Exception as e:
        print("[HATA]", e)

def lock_pc():
    print("[AKSIYON] Win+L -> Kilitleniyor")
    send_combo([KeyCode.LEFT_UI, KeyCode.L])
    print("[GECIKME] Kilitlendi! 15 saniye bekleniyor (Sifre girme suresi)...")
    time.sleep(15) # Kilitlendikten sonra 15 saniye boyunca hicbir sey yapma
    print("[GECIKME] 15 saniye bitti, normal taramaya donuluyor.")

def open_vscode():
    print("[AKSIYON] VSCode aciliyor")
    send_combo([KeyCode.LEFT_UI, KeyCode.R], hold_ms=120)
    time.sleep_ms(600)
    for key in [KeyCode.C, KeyCode.O, KeyCode.D, KeyCode.E]:
        send_combo([key], hold_ms=40)
        time.sleep_ms(30)
    time.sleep_ms(150)
    send_combo([KeyCode.ENTER], hold_ms=80)

# ==================== BLE TARAMA ====================
ble = bluetooth.BLE()
ble.active(True)
last_seen_ms = time.ticks_ms()
near_streak = far_streak = 0
state = "FAR"
pending_action = None

def bt_irq(event, data):
    global last_seen_ms, near_streak, far_streak, state, pending_action
    if event == 5:
        addr_type, addr, adv_type, rssi, adv_data = data
        if bytes(addr) != TARGET_MAC:
            return
        last_seen_ms = time.ticks_ms()
        if rssi >= NEAR_RSSI:
            near_streak += 1; far_streak = 0
        elif rssi <= FAR_RSSI:
            far_streak += 1; near_streak = 0
        else:
            near_streak = far_streak = 0
            
        print("[LOG] RSSI=%d state=%s near=%d far=%d" % (rssi, state, near_streak, far_streak))
        
        if state == "FAR" and near_streak >= CONFIRM_COUNT:
            state = "NEAR"
            pending_action = "OPEN_VSCODE"
        elif state == "NEAR" and far_streak >= CONFIRM_COUNT:
            state = "FAR"
            pending_action = "LOCK"

ble.irq(bt_irq)
ble.gap_scan(0, 30000, 30000, True)

# ==================== ANA DONGU ====================
lock_cooldown_until = 0

try:
    while True:
        time.sleep_ms(200)
        
        if state == "NEAR" and time.ticks_diff(time.ticks_ms(), last_seen_ms) > NOT_SEEN_TIMEOUT_MS:
            state = "FAR"
            pending_action = "LOCK"
            
        if pending_action == "LOCK":
            pending_action = None
            lock_pc()
            lock_cooldown_until = time.ticks_add(time.ticks_ms(), LOCK_COOLDOWN_MS)
            
        elif pending_action == "OPEN_VSCODE":
            pending_action = None
            now = time.ticks_ms()
            if time.ticks_diff(now, lock_cooldown_until) < 0:
                time.sleep_ms(time.ticks_diff(lock_cooldown_until, now))
            if state == "NEAR":
                open_vscode()

except KeyboardInterrupt:
    print("[SISTEM] Durduruldu. REPL serbest.")