import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

import serial
from serial.tools import list_ports


class LogViewer:
    def __init__(self, root):
        self.root = root
        self.root.title("BLE Finder - Canli Log")
        self.root.geometry("760x480")
        self.root.minsize(520, 320)

        self.serial_port = None
        self.reader_thread = None
        self.stop_reader = threading.Event()
        self.log_queue = queue.Queue()
        self.program_running = True

        toolbar = ttk.Frame(root, padding=8)
        toolbar.pack(fill="x")

        ttk.Label(toolbar, text="COM port:").pack(side="left")
        self.port_var = tk.StringVar()
        self.port_box = ttk.Combobox(
            toolbar, textvariable=self.port_var, state="readonly", width=18
        )
        self.port_box.pack(side="left", padx=(6, 8))

        self.refresh_button = ttk.Button(
            toolbar, text="Yenile", command=self.refresh_ports
        )
        self.refresh_button.pack(side="left")

        self.connect_button = ttk.Button(
            toolbar, text="Baglan", command=self.toggle_connection
        )
        self.connect_button.pack(side="left", padx=8)

        self.stop_button = ttk.Button(
            toolbar, text="Durdur", command=self.toggle_device_program
        )
        self.stop_button.pack(side="left")

        self.status_var = tk.StringVar(value="Bagli degil")
        ttk.Label(toolbar, textvariable=self.status_var).pack(side="right")

        log_frame = ttk.Frame(root, padding=(8, 0, 8, 8))
        log_frame.pack(fill="both", expand=True)

        self.log_text = tk.Text(
            log_frame,
            wrap="none",
            state="disabled",
            background="#111827",
            foreground="#d1fae5",
            insertbackground="white",
        )
        self.log_text.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(
            log_frame, orient="vertical", command=self.log_text.yview
        )
        scrollbar.pack(side="right", fill="y")
        self.log_text.configure(yscrollcommand=scrollbar.set)

        self.refresh_ports()
        self.root.after(100, self.process_log_queue)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def refresh_ports(self):
        port_info = list(list_ports.comports())
        port_info.sort(
            key=lambda port: (
                "bluetooth" in (port.description or "").lower(),
                port.device,
            )
        )
        ports = [port.device for port in port_info]
        self.port_box["values"] = ports
        if ports and self.port_var.get() not in ports:
            self.port_var.set(ports[0])
        elif not ports:
            self.port_var.set("")

    def toggle_connection(self):
        if self.serial_port and self.serial_port.is_open:
            self.disconnect()
        else:
            self.connect()

    def connect(self):
        port = self.port_var.get()
        if not port:
            messagebox.showwarning("Port yok", "Once bir COM portu secin.")
            return

        try:
            self.serial_port = serial.Serial(port, 115200, timeout=0.2)
        except serial.SerialException as error:
            messagebox.showerror("Baglanti hatasi", str(error))
            return

        self.stop_reader.clear()
        self.reader_thread = threading.Thread(target=self.read_serial, daemon=True)
        self.reader_thread.start()
        self.connect_button.configure(text="Baglantiyi kes")
        self.status_var.set(f"Bagli: {port}")
        self.write_log(f"[SISTEM] {port} dinleniyor...\n")

    def disconnect(self):
        self.stop_reader.set()
        serial_port = self.serial_port
        self.serial_port = None
        if serial_port:
            serial_port.close()
        if self.reader_thread and self.reader_thread.is_alive():
            self.reader_thread.join(timeout=1)
        self.reader_thread = None
        self.connect_button.configure(text="Baglan")
        self.status_var.set("Bagli degil")

    def toggle_device_program(self):
        if self.program_running:
            self.stop_device_program()
        else:
            self.start_device_program()

    def stop_device_program(self):
        if not self.serial_port or not self.serial_port.is_open:
            messagebox.showwarning("Baglanti yok", "Once Pico'ya baglanin.")
            return

        try:
            for _ in range(3):
                self.serial_port.write(b"\x03")
                self.serial_port.flush()
                time.sleep(0.15)
            self.write_log("[SISTEM] Durdurma sinyali gonderildi (Ctrl+C x3).\n")
            self.program_running = False
            self.stop_button.configure(text="Baslat")
            self.status_var.set("Pico durdu")
        except serial.SerialException as error:
            messagebox.showerror("Durdurma hatasi", str(error))

    def start_device_program(self):
        if not self.serial_port or not self.serial_port.is_open:
            messagebox.showwarning("Baglanti yok", "Once Pico'ya baglanin.")
            return

        port = self.port_var.get()
        try:
            self.serial_port.write(b"\x04")
            self.serial_port.flush()
            self.write_log("[SISTEM] Baslatma sinyali gonderildi (Ctrl+D).\n")
            self.program_running = True
            self.stop_button.configure(text="Durdur")
            self.status_var.set("Pico baslatiliyor")
            self.disconnect()
            self.root.after(1000, self.reconnect_after_reset, port)
        except serial.SerialException as error:
            messagebox.showerror("Baslatma hatasi", str(error))

    def reconnect_after_reset(self, port):
        self.refresh_ports()
        if port in self.port_box["values"]:
            self.port_var.set(port)
            self.connect()
            self.status_var.set(f"Bagli: {port} - Pico calisiyor")
        else:
            self.status_var.set("Pico yeniden baglanmadi")

    def read_serial(self):
        while not self.stop_reader.is_set() and self.serial_port:
            try:
                line = self.serial_port.readline()
                if line:
                    text = line.decode("utf-8", errors="replace")
                    self.log_queue.put(text)
            except serial.SerialException as error:
                if not self.stop_reader.is_set():
                    self.log_queue.put(f"[HATA] Seri baglanti kesildi: {error}\n")
                break

    def process_log_queue(self):
        try:
            while True:
                self.write_log(self.log_queue.get_nowait())
        except queue.Empty:
            pass
        self.root.after(100, self.process_log_queue)

    def write_log(self, text):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def close(self):
        self.disconnect()
        self.root.destroy()


root = tk.Tk()
LogViewer(root)
root.mainloop()
