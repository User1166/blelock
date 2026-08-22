import asyncio
from bleak import BleakScanner

async def cihazlari_bul():
    print("📡 Etraftaki Bluetooth cihazları taranıyor (5 saniye)...\n")
    devices = await BleakScanner.discover(timeout=5.0)
    
    print(f"{'CİHAZ ADI':<30} | {'MAC / ADRES'}")
    print("-" * 60)
    for d in devices:
        isim = d.name if d.name else "Bilinmeyen Cihaz"
        print(f"{isim:<30} | {d.address}")

if __name__ == "__main__":
    asyncio.run(cihazlari_bul())