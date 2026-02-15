import tkinter as tk
from tkinter import messagebox, filedialog
import subprocess
import psutil
import ctypes
import time
import threading
import json
import os

# --- NATIVE WINDOWS API HELPERS ---
kernel32 = ctypes.windll.kernel32
user32 = ctypes.windll.user32
PROCESS_ALL_ACCESS = 0x1F0FFF
MEM_COMMIT, MEM_RESERVE = 0x00001000, 0x00002000
PAGE_READWRITE = 0x04
SW_HIDE, SW_SHOW = 0, 5

def inject_dll(pid, dll_path):
    dll_path = os.path.abspath(dll_path)
    if not os.path.exists(dll_path): return False
    h_proc = kernel32.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not h_proc: return False
    arg_addr = kernel32.VirtualAllocEx(h_proc, 0, len(dll_path)+1, MEM_COMMIT|MEM_RESERVE, PAGE_READWRITE)
    kernel32.WriteProcessMemory(h_proc, arg_addr, dll_path.encode('ascii'), len(dll_path), None)
    h_loadlib = kernel32.GetProcAddress(kernel32.GetModuleHandleA(b"kernel32.dll"), b"LoadLibraryA")
    kernel32.CreateRemoteThread(h_proc, None, 0, h_loadlib, arg_addr, 0, None)
    return True

def get_hwnds_for_pid(pid):
    hwnds = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)
    def cb(hwnd, _):
        if user32.IsWindowEnabled(hwnd):
            _, f_pid = ctypes.c_ulong(), ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(f_pid))
            if f_pid.value == pid: hwnds.append(hwnd)
        return True
    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return hwnds

class ModuleManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("vSRO Manager")
        self.root.geometry("750x700")
        
        self.modules = ["GlobalManager", "MachineManager", "DownloadServer", "GatewayServer", "FarmManager", "AgentServer", "ShardManager", "GameServer"]
        self.running = True
        
        self.load_config()
        self.create_ui()
        
        threading.Thread(target=self.monitor_loop, daemon=True).start()

    def load_config(self):
        self.config = {}
        if os.path.exists("config.json"):
            with open("config.json", "r") as f: self.config = json.load(f)
        for mod in self.modules:
            if mod not in self.config: self.config[mod] = {"exe": "", "dll": "", "hidden": False}
            self.config[mod]["hidden"] = False 

    def save_config(self):
        with open("config.json", "w") as f: json.dump(self.config, f, indent=4)

    def create_ui(self):
        container = tk.Frame(self.root, padx=10, pady=10)
        container.pack(fill="both", expand=True)
        
        header_row = tk.Frame(container)
        header_row.pack(fill="x", pady=5)
        tk.Label(header_row, text="Module", width=15, font=("Arial", 10, "bold")).pack(side="left")
        tk.Label(header_row, text="Status", width=12, font=("Arial", 10, "bold")).pack(side="left")
        tk.Label(header_row, text="CPU %", width=8, font=("Arial", 10, "bold")).pack(side="left")
        tk.Label(header_row, text="RAM (MB)", width=10, font=("Arial", 10, "bold")).pack(side="left")

        self.rows = {}
        for mod in self.modules:
            row = tk.Frame(container, pady=3, relief="groove", bd=1); row.pack(fill="x", pady=1)
            tk.Label(row, text=mod, width=15, anchor="w").pack(side="left", padx=5)
            lbl_s = tk.Label(row, text="Stopped", width=12, fg="red"); lbl_s.pack(side="left")
            lbl_cpu = tk.Label(row, text="0.0%", width=8); lbl_cpu.pack(side="left")
            lbl_ram = tk.Label(row, text="0 MB", width=10); lbl_ram.pack(side="left")

            f_btns = tk.Frame(row); f_btns.pack(side="right", padx=5)
            tk.Button(f_btns, text="⚙", width=3, command=lambda m=mod: self.open_config(m)).pack(side="right", padx=2)
            b_h = tk.Button(f_btns, text="Hide", width=6, state="disabled", command=lambda m=mod: self.toggle_visibility(m)); b_h.pack(side="right", padx=2)
            b_s = tk.Button(f_btns, text="Start", width=6, command=lambda m=mod: self.toggle_process(m)); b_s.pack(side="right", padx=2)
            
            self.rows[mod] = {
                "status_lbl": lbl_s, "cpu_lbl": lbl_cpu, "ram_lbl": lbl_ram,
                "start_btn": b_s, "hide_btn": b_h, "pid": None, "proc_obj": None 
            }

        # --- ACTION BUTTONS ---
        btn_container = tk.Frame(self.root, pady=10)
        btn_container.pack(fill="x", padx=20)

        # Row 1: Start All
        tk.Button(btn_container, text="Start All Sequence (Skip Running)", bg="#aaffaa", height=2, command=self.start_all_sequence).pack(fill="x", pady=5)

        # Row 2: Show / Hide All
        row2 = tk.Frame(btn_container)
        row2.pack(fill="x", pady=5)
        tk.Button(row2, text="Show All Modules", bg="#e1e1e1", height=2, command=lambda: self.bulk_visibility(False)).pack(side="left", expand=True, fill="x", padx=2)
        tk.Button(row2, text="Hide All Modules", bg="#e1e1e1", height=2, command=lambda: self.bulk_visibility(True)).pack(side="left", expand=True, fill="x", padx=2)

        # Row 3: Close All
        tk.Button(btn_container, text="Close All Modules", bg="#ffaaaa", height=2, command=self.close_all_modules).pack(fill="x", pady=5)

    def open_config(self, m):
        t = tk.Toplevel(self.root); t.title(f"Config: {m}"); t.geometry("500x180")
        tk.Label(t, text="EXE Path:").pack(anchor="w", padx=10)
        f_exe = tk.Frame(t); f_exe.pack(fill="x", padx=10)
        e_exe = tk.Entry(f_exe); e_exe.insert(0, self.config[m]["exe"]); e_exe.pack(side="left", fill="x", expand=True)
        tk.Button(f_exe, text="...", command=lambda: self.browse(e_exe)).pack(side="right")
        tk.Label(t, text="DLL Path:").pack(anchor="w", padx=10, pady=(10,0))
        f_dll = tk.Frame(t); f_dll.pack(fill="x", padx=10)
        e_dll = tk.Entry(f_dll); e_dll.insert(0, self.config[m]["dll"]); e_dll.pack(side="left", fill="x", expand=True)
        tk.Button(f_dll, text="...", command=lambda: self.browse(e_dll)).pack(side="right")
        def sv():
            self.config[m]["exe"], self.config[m]["dll"] = e_exe.get(), e_dll.get(); self.save_config(); t.destroy()
        tk.Button(t, text="Save Settings", command=sv, bg="#ccffcc").pack(pady=15)

    def browse(self, entry):
        f = filedialog.askopenfilename(); 
        if f: entry.delete(0, tk.END); entry.insert(0, f)

    def toggle_process(self, mod):
        row = self.rows[mod]
        if row["pid"] and psutil.pid_exists(row["pid"]):
            try: psutil.Process(row["pid"]).terminate()
            except: pass
            return
        
        exe = self.config[mod]["exe"]
        if not os.path.exists(exe): return
        
        self.config[mod]["hidden"] = False 
        p = subprocess.Popen(exe, creationflags=subprocess.CREATE_NEW_CONSOLE, cwd=os.path.dirname(exe))
        row["pid"] = p.pid
        row["proc_obj"] = psutil.Process(p.pid)
        row["proc_obj"].cpu_percent(interval=None) 
        
        time.sleep(3)
        if self.config[mod]["dll"]: inject_dll(p.pid, self.config[mod]["dll"])

    def toggle_visibility(self, mod, force_state=None):
        pid = self.rows[mod]["pid"]
        if not pid or not psutil.pid_exists(pid): return
        hwnds = get_hwnds_for_pid(pid)
        if not hwnds: return
        
        # If force_state is provided (True for Hide, False for Show)
        if force_state is not None:
            self.config[mod]["hidden"] = force_state
        else:
            self.config[mod]["hidden"] = not self.config[mod]["hidden"]
            
        is_h = self.config[mod]["hidden"]
        for h in hwnds: user32.ShowWindow(h, SW_HIDE if is_h else SW_SHOW)

    def bulk_visibility(self, hide_state):
        for mod in self.modules:
            self.toggle_visibility(mod, force_state=hide_state)

    def close_all_modules(self):
        if messagebox.askyesno("Confirm", "Close ALL running modules?"):
            for mod in self.modules:
                pid = self.rows[mod]["pid"]
                if pid and psutil.pid_exists(pid):
                    try: psutil.Process(pid).terminate()
                    except: pass

    def monitor_loop(self):
        while self.running:
            for mod in self.modules:
                row = self.rows[mod]
                pid = row["pid"]
                is_running = False
                if pid and psutil.pid_exists(pid):
                    try:
                        if not row["proc_obj"]: row["proc_obj"] = psutil.Process(pid)
                        p = row["proc_obj"]
                        if p.status() != psutil.STATUS_ZOMBIE:
                            is_running = True
                            mem = p.memory_info().rss / (1024 * 1024)
                            cpu = p.cpu_percent(interval=None) 
                            row["cpu_lbl"].config(text=f"{cpu:.1f}%")
                            row["ram_lbl"].config(text=f"{mem:.1f} MB")
                    except: pass

                if is_running:
                    row["start_btn"].config(text="Stop")
                    row["hide_btn"].config(state="normal", text="Show" if self.config[mod]["hidden"] else "Hide")
                    row["status_lbl"].config(text="Hidden" if self.config[mod]["hidden"] else "Running", fg="green")
                else:
                    row["pid"] = None; row["proc_obj"] = None
                    row["cpu_lbl"].config(text="0.0%"); row["ram_lbl"].config(text="0 MB")
                    row["start_btn"].config(text="Start"); row["hide_btn"].config(state="disabled")
                    row["status_lbl"].config(text="Stopped", fg="red")
            time.sleep(1)

    def start_all_sequence(self):
        def seq():
            for m in self.modules:
                if self.rows[m]["pid"] and psutil.pid_exists(self.rows[m]["pid"]):
                    continue
                self.toggle_process(m)
                time.sleep(5) 
                self.toggle_visibility(m, force_state=True)
                time.sleep(1)
        threading.Thread(target=seq, daemon=True).start()

    def on_closing(self):
        if messagebox.askyesno("Exit", "Do you want to close the Manager? (Modules will keep running unless you clicked Close All)"):
            self.running = False
            self.save_config(); self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ModuleManagerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()