# PyInstaller recipe: a folder app (starts faster and trips antivirus less than a single file).
# Build from a neutral folder, e.g.  pyinstaller --noconfirm netpulse.spec
import os

from PyInstaller.utils.hooks import collect_submodules

# NETPULSE_WINDOWLESS=1 builds the Microsoft Store variant: same program, no console window (it can be stopped from the dashboard).
WINDOWLESS = os.environ.get("NETPULSE_WINDOWLESS") == "1"

hidden = (collect_submodules("uvicorn") + collect_submodules("keyring.backends")
          + ["win32ctypes.core._common", "win32ctypes.core.ctypes._common", "win32ctypes.pywin32.win32cred", "win32ctypes.pywin32.pywintypes"])

a = Analysis(["run.py"], pathex=["."],
             datas=[("static", "static"), ("netpulse/data", "netpulse/data")],
             hiddenimports=hidden, excludes=["tkinter", "pytest", "httpx", "PIL"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="NetPulse", console=not WINDOWLESS, icon="assets/netpulse.ico")
coll = COLLECT(exe, a.binaries, a.datas, name="NetPulse")
