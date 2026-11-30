# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_data_files

datas = []
binaries = []
hiddenimports = []

# 1. Собираем natasha и её зависимости
for pkg in ['natasha', 'yargy', 'razdel', 'slovnet', 'pymorphy2', 'pymorphy3', 'pymorphy2_dicts_ru']:
    try:
        tmp_ret = collect_all(pkg)
        datas += tmp_ret[0]
        binaries += tmp_ret[1]
        hiddenimports += tmp_ret[2]
    except Exception:
        pass

# 2. onnx-asr (загрузчик моделей GigaAM) и onnxruntime
for pkg in ['onnx_asr', 'onnxruntime']:
    tmp_datas, tmp_binaries, tmp_hidden = collect_all(pkg)
    datas += tmp_datas; binaries += tmp_binaries; hiddenimports += tmp_hidden

# 3. huggingface_hub (скачивание модели при первом запуске)
tmp_datas, tmp_binaries, tmp_hidden = collect_all('huggingface_hub')
datas += tmp_datas; binaries += tmp_binaries; hiddenimports += tmp_hidden

# 4. pynput (горячие клавиши)
tmp_datas, tmp_binaries, tmp_hidden = collect_all('pynput')
datas += tmp_datas; binaries += tmp_binaries; hiddenimports += tmp_hidden

# 5. sounddevice
datas += collect_data_files('sounddevice')

# 6. Polyvoice (Диаризация спикеров) - НОВОЕ
try:
    tmp_datas, tmp_binaries, tmp_hidden = collect_all('polyvoice')
    datas += tmp_datas; binaries += tmp_binaries; hiddenimports += tmp_hidden
except Exception:
    pass

# 7. PySide6 (Графический интерфейс) - НОВОЕ
try:
    tmp_datas, tmp_binaries, tmp_hidden = collect_all('PySide6')
    datas += tmp_datas; binaries += tmp_binaries; hiddenimports += tmp_hidden
except Exception:
    pass

# config.json рядом с .exe
if os.path.exists('config.json'):
    datas.append(('config.json', '.'))

# Скрытые импорты
hiddenimports += [
    'soundcard',              
    'sounddevice',
    'pyperclip',
    'PIL._tkinter_finder',
    'psutil',
    'multiprocessing',
    'multiprocessing.spawn',
    'multiprocessing.popen_spawn_win32',
    'Polyvoice', # на случай, если имя папки внутри модуля отличается
]

if sys.platform == 'win32':
    hiddenimports += [
        'pynput.keyboard._win32',
        'pynput.mouse._win32',
        'pystray._win32',
        'PySide6.QtCore',
        'PySide6.QtGui',
        'PySide6.QtWidgets'
    ]
elif sys.platform.startswith('linux'):
    hiddenimports += [
        'pynput.keyboard._xorg',
        'pynput.mouse._xorg',
        'pystray._xorg',
        'evdev',              
        'evdev._input',       
        'evdev._ecodes',      
    ]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SuperDictate',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='app.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='SuperDictate',
)