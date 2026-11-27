"""Enroll Sync loader.
Runs the app code straight from CODE_URL (GitHub Pages). Nothing is saved on this PC.
If the link is removed, empty or marked disabled, the app will not start, and a running app stops itself
(the sync is asked to stop first, so a running cycle can finish its current machine).
"""
import sys
sys.dont_write_bytecode = True
import base64, json, os, threading, time, types, urllib.error, urllib.request, zlib

CODE_URL = 'https://timeofficetimeoffice35-gif.github.io/Enrollment-Management-System/'     # code repo ka Pages link (Settings > Pages)
FILES = ['enroll_sync.py']
TIMEOUT = 10
CHECK_MIN = 5          # a running app re-checks the link every 5 minutes
STOP_WAIT = 15         # seconds given to a running sync cycle to stop before the app exits

# Libraries used by the downloaded code - imported here only so PyInstaller packs them into the exe.
try:
    import csv, hashlib, hmac, http.cookiejar, io, queue, re, shutil, smtplib, socket, sqlite3, ssl, tempfile, zipfile   # noqa: F401
    import datetime, email.message, html, html.parser, urllib.parse   # noqa: F401
    import tkinter, tkinter.ttk, tkinter.filedialog, tkinter.messagebox   # noqa: F401
    import openpyxl, openpyxl.cell, xlrd   # noqa: F401
    import selenium, selenium.webdriver   # noqa: F401  -- Decibel employee list (real browser)
    import selenium.webdriver.common.by, selenium.webdriver.common.keys, selenium.webdriver.support.ui   # noqa: F401
    import selenium.webdriver.edge.service, selenium.webdriver.chrome.service   # noqa: F401
    import win32com.client, pythoncom, pywintypes   # noqa: F401  -- ZKTeco SDK (zkemkeeper) is a COM object
except ImportError:
    pass

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
G = {}                 # globals of the running app (so the watchdog can reach its STOP event)


def fetch():
    """-> ('ok', {file: source}) | ('gone', reason) link removed / disabled / broken | ('offline', reason) no internet."""
    try:
        req = urllib.request.Request(f"{CODE_URL.rstrip('/')}/data.txt?t={int(time.time())}",
                                     headers={'Cache-Control': 'no-cache', 'User-Agent': 'EnrollSync'})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read()
    except urllib.error.HTTPError as ex:
        return ('gone', f'HTTP {ex.code}') if ex.code in (404, 410) else ('offline', f'HTTP {ex.code}')
    except Exception as ex:
        return 'offline', str(ex)
    try:
        d = json.loads(zlib.decompress(base64.b64decode(raw)).decode('utf-8'))
        if '__disabled__' in d:
            return 'gone', 'disabled (' + str(d['__disabled__']) + ')'
        for f in FILES:
            compile(d[f], f, 'exec')            # KeyError = file missing
    except Exception as ex:
        return 'gone', f'invalid or incomplete code ({ex!r})'
    return 'ok', d


def fail(msg):
    import tkinter
    from tkinter import messagebox
    r = tkinter.Tk(); r.withdraw()
    messagebox.showerror('Enroll Sync', msg)
    sys.exit(1)


def stop_app(reason):
    ev = G.get('STOP')
    if ev is not None:                          # ask the sync to stop between machines instead of cutting it off
        try:
            ev.set()
            time.sleep(STOP_WAIT)
        except Exception:
            pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, f'Enroll Sync has been disabled.\n{reason}', 'Enroll Sync', 0x10)
    except Exception:
        pass
    os._exit(1)


def watchdog():
    while True:
        time.sleep(CHECK_MIN * 60)
        st, info = fetch()
        if st == 'gone':
            time.sleep(60)                      # confirm once, in case a deploy was just running
            st, info = fetch()
            if st == 'gone':
                stop_app(info)


def run(code):
    """Run the app from memory (nothing written to disk)."""
    G.update({'__name__': '__main__', '__file__': os.path.join(BASE, 'enroll_sync.py')})
    exec(compile(code['enroll_sync.py'], 'enroll_sync.py', 'exec'), G)


def main():
    st, info = fetch()
    if st == 'gone':
        fail(f'Enroll Sync is disabled.\n{info}')
    if st != 'ok':
        fail(f'Internet connection is required to start Enroll Sync.\n{info}')
    threading.Thread(target=watchdog, daemon=True).start()
    run(info)


if __name__ == '__main__':
    main()
