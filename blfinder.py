import asyncio
import time
import threading
import tkinter as tk
from bleak import BleakScanner

HEDEF_CIHAZ = "PicoW_Radar_Hedef"
ZAMAN_ASIMI_SANIYE = 3.0  # Kaç saniye sinyal gelmezse kopmuş sayılsın?

class KalmanFilter:
    def __init__(self, process_variance=1e-3, measurement_variance=1e-1):
        self.process_variance = process_variance
        self.measurement_variance = measurement_variance
        self.posteri_estimate = -60.0
        self.posteri_error_estimate = 1.0

    def update(self, measurement):
        priori_estimate = self.posteri_estimate
        priori_error_estimate = self.posteri_error_estimate + self.process_variance
        blending_factor = priori_error_estimate / (priori_error_estimate + self.measurement_variance)
        self.posteri_estimate = priori_estimate + blending_factor * (measurement - priori_estimate)
        self.posteri_error_estimate = (1 - blending_factor) * priori_error_estimate
        return self.posteri_estimate

kalman = KalmanFilter()

son_zaman = time.time()
son_sinyal_zamani = 0  # Son başarılı sinyalin alındığı zaman
son_filtrelenmis = None

guncel_durum = "ARANIYOR..."
guncel_ok = "🔍"
guncel_renk = "yellow"
ham_rssi = 0
filtrelenmis_rssi = 0.0
baglantida_mi = False

def cihaz_bulundu(device, advertisement_data):
    global son_filtrelenmis, son_zaman, son_sinyal_zamani, guncel_durum, guncel_ok, guncel_renk, ham_rssi, filtrelenmis_rssi, baglantida_mi
    
    cihaz_adi = device.name or advertisement_data.local_name or ""
    
    if HEDEF_CIHAZ.lower() in cihaz_adi.lower() or device.address == HEDEF_CIHAZ:
        su_an = time.time()
        son_sinyal_zamani = su_an
        baglantida_mi = True
        
        ham_rssi = advertisement_data.rssi
        filtrelenmis_rssi = kalman.update(ham_rssi)
        
        if son_filtrelenmis is not None:
            zaman_farki = su_an - son_zaman
            if zaman_farki > 0.3:
                turev = (filtrelenmis_rssi - son_filtrelenmis) / zaman_farki
                
                if turev > 0.8:
                    guncel_ok = "⬆️"
                    guncel_durum = "DOĞRU YÖN\n(Yaklaşıyorsun)"
                    guncel_renk = "#00FF00"
                elif turev < -0.8:
                    guncel_ok = "⬇️"
                    guncel_durum = "YANLIŞ YÖN\n(Geri Dön)"
                    guncel_renk = "#FF3333"
                else:
                    guncel_ok = "🔄"
                    guncel_durum = "SABİT / BELİRSİZ\n(Yürümeye devam et)"
                    guncel_renk = "orange"
                    
                son_filtrelenmis = filtrelenmis_rssi
                son_zaman = su_an
        else:
            son_filtrelenmis = filtrelenmis_rssi
            son_zaman = su_an

def bluetooth_thread_baslat():
    async def tara():
        scanner = BleakScanner(detection_callback=cihaz_bulundu)
        await scanner.start()
        while True:
            await asyncio.sleep(0.1)
            
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(tara())

# --- GUI ---
def arayuz_guncelle():
    global baglantida_mi, guncel_durum, guncel_ok, guncel_renk
    
    su_an = time.time()
    
    # Zaman aşımı kontrolü (3 saniyedir sinyal yoksa)
    if son_sinyal_zamani > 0 and (su_an - son_sinyal_zamani) > ZAMAN_ASIMI_SANIYE:
        baglantida_mi = False
        guncel_ok = "⚠️"
        guncel_durum = "SİNYAL KESİLDİ!\nYeniden aranıyor..."
        guncel_renk = "#FF0000"
        rssi_etiketi.config(text="Sinyal Yok (Cihaz kapsama alanı dışında veya kapalı)")
    else:
        if baglantida_mi:
            rssi_etiketi.config(text=f"Ham: {ham_rssi} dBm | Filtrelenmiş: {filtrelenmis_rssi:.1f} dBm")
        else:
            rssi_etiketi.config(text="Cihaz aranıyor...")

    ok_etiketi.config(text=guncel_ok, fg=guncel_renk)
    durum_etiketi.config(text=guncel_durum, fg=guncel_renk)
    
    pencere.after(200, arayuz_guncelle)

pencere = tk.Tk()
pencere.title("Pico W Bluetooth Radar")
pencere.geometry("500x600")
pencere.configure(bg="#121212")

baslik = tk.Label(pencere, text=f"Hedef: {HEDEF_CIHAZ}", font=("Helvetica", 16, "bold"), bg="#121212", fg="white")
baslik.pack(pady=20)

ok_etiketi = tk.Label(pencere, text="🔍", font=("Helvetica", 120), bg="#121212", fg="yellow")
ok_etiketi.pack(pady=30)

durum_etiketi = tk.Label(pencere, text="ARANIYOR...", font=("Helvetica", 18, "bold"), bg="#121212", fg="yellow")
durum_etiketi.pack(pady=10)

rssi_etiketi = tk.Label(pencere, text="Cihaz aranıyor...", font=("Helvetica", 12), bg="#121212", fg="#888888")
rssi_etiketi.pack(pady=20)

t = threading.Thread(target=bluetooth_thread_baslat, daemon=True)
t.start()

arayuz_guncelle()
pencere.mainloop()