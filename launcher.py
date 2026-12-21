import tkinter as tk
from tkinter import messagebox
import subprocess
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
APP_FILE = FOLDER / 'app.py'
UV_PATH = Path.home() / '.local' / 'bin' / 'uv.exe'
process = None
BG, PANEL, CARD = '#090F1C', '#111D30', '#16243A'
CYAN, CYAN_DARK, WHITE, MUTED = '#55E6F8', '#008FA5', '#F1F7FF', '#92A8C0'
GREEN, ORANGE, RED, BORDER = '#62E6B0', '#FFC76B', '#FF708B', '#263B56'

def set_status(message, color):
    status_label.config(text=message, fg=color)

def add_log(message):
    log_label.config(text=message)

def run_program():
    global process
    if process is not None and process.poll() is None:
        set_status('● ALREADY RUNNING', GREEN)
        return
    if not APP_FILE.is_file():
        messagebox.showerror('File Missing', 'Cannot find app.py.\nKeep launcher.py and app.py in the same folder.')
        return
    if not UV_PATH.is_file():
        messagebox.showerror('UV Missing', 'Cannot find uv.exe at:\n' + str(UV_PATH))
        return
    try:
        command = [str(UV_PATH), 'run', '--python', '3.11', '--with', 'opencv-python', '--with', 'mediapipe', '--with', 'pyautogui', '--with', 'uiautomation', 'python', str(APP_FILE)]
        process = subprocess.Popen(command, cwd=str(FOLDER), creationflags=subprocess.CREATE_NO_WINDOW)
        set_status('● STARTING...', CYAN)
        add_log('Starting hand gesture controller...')
    except Exception as error:
        process = None
        set_status('● ERROR', RED)
        messagebox.showerror('Launch Error', str(error))

def stop_program():
    global process
    if process is None or process.poll() is not None:
        set_status('● READY', ORANGE)
        add_log('Controller is not running.')
        return
    try:
        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW)
        process = None
        set_status('● STOPPED', ORANGE)
        add_log('Hand controller stopped.')
    except Exception as error:
        set_status('● STOP ERROR', RED)
        add_log(str(error))

def check_process():
    global process
    if process is not None:
        if process.poll() is None:
            if status_label.cget('text') == '● STARTING...':
                set_status('● PROGRAM RUNNING', GREEN)
                add_log('Hand controller is active.')
        else:
            process = None
            set_status('● READY TO START', ORANGE)
            add_log('Hand controller has closed.')
    root.after(600, check_process)

def close_launcher():
    if process is not None and process.poll() is None:
        stop_program()
    root.destroy()

root = tk.Tk()
root.title('Virtual Controller')
root.geometry('520x650')
root.resizable(False, False)
root.configure(bg=BG)
root.protocol('WM_DELETE_WINDOW', close_launcher)
top = tk.Frame(root, bg=BG)
top.pack(fill='x', padx=30, pady=(25, 10))
tk.Label(top, text='◈  VIRTUAL CONTROLLER', font=('Segoe UI', 13, 'bold'), fg=CYAN, bg=BG).pack(side='left')
tk.Label(top, text='DESKTOP / V1.0', font=('Segoe UI', 9), fg=MUTED, bg=BG).pack(side='right')
tk.Frame(root, bg=BORDER, height=1).pack(fill='x', padx=30, pady=10)
tk.Label(root, text='✦', font=('Segoe UI Symbol', 45), fg=CYAN, bg=BG).pack(pady=(8, 0))
tk.Label(root, text='CONTROL BEYOND TOUCH', font=('Segoe UI', 21, 'bold'), fg=WHITE, bg=BG).pack(pady=(4, 5))
tk.Label(root, text='Move. Scroll. Type. All with your hands.', font=('Segoe UI', 11), fg=MUTED, bg=BG).pack(pady=(0, 18))
panel = tk.Frame(root, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
panel.pack(fill='x', padx=32, pady=7)
tk.Label(panel, text='SYSTEM STATUS', font=('Segoe UI', 9, 'bold'), fg=MUTED, bg=PANEL).pack(pady=(17, 6))
status_label = tk.Label(panel, text='● READY TO START', font=('Segoe UI', 14, 'bold'), fg=ORANGE, bg=PANEL)
status_label.pack(pady=(0, 16))
features = tk.Frame(root, bg=BG)
features.pack(fill='x', padx=30, pady=18)
for symbol, label in [('◉', 'CURSOR'), ('↕', 'SCROLL'), ('⌨', 'KEYBOARD')]:
    item = tk.Frame(features, bg=CARD, width=145, height=87, highlightbackground=BORDER, highlightthickness=1)
    item.pack(side='left', expand=True, padx=3)
    item.pack_propagate(False)
    tk.Label(item, text=symbol, font=('Segoe UI Symbol', 23), fg=CYAN, bg=CARD).pack(pady=(10, 2))
    tk.Label(item, text=label, font=('Segoe UI', 9, 'bold'), fg=WHITE, bg=CARD).pack()
run_button = tk.Button(root, text='▶    RUN PROGRAM', font=('Segoe UI', 13, 'bold'), bg=CYAN_DARK, fg=WHITE, activebackground='#00B9CF', activeforeground=WHITE, relief='flat', bd=0, height=2, cursor='hand2', command=run_program)
run_button.pack(fill='x', padx=38, pady=7)
stop_button = tk.Button(root, text='■    STOP PROGRAM', font=('Segoe UI', 13, 'bold'), bg='#2C3D55', fg=WHITE, activebackground='#405673', activeforeground=WHITE, relief='flat', bd=0, height=2, cursor='hand2', command=stop_program)
stop_button.pack(fill='x', padx=38, pady=7)
tk.Label(root, text='ACTIVITY', font=('Segoe UI', 9, 'bold'), fg=MUTED, bg=BG).pack(anchor='w', padx=39, pady=(17, 5))
log_panel = tk.Frame(root, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
log_panel.pack(fill='x', padx=38)
log_label = tk.Label(log_panel, text='Ready. Press RUN PROGRAM to begin.', font=('Consolas', 9), fg=GREEN, bg=PANEL, anchor='w', justify='left', wraplength=415)
log_label.pack(fill='x', padx=12, pady=11)
tk.Label(root, text='POWERED BY HAND TRACKING  •  WINDOWS', font=('Segoe UI', 8), fg='#60758D', bg=BG).pack(side='bottom', pady=13)
root.after(600, check_process)
root.mainloop()
