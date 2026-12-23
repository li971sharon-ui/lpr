"""Per-user Windows entry point. All writes outside the app go to the user's profile."""
import ctypes
import hashlib
import os
from pathlib import Path
import runpy
import socket
import sys
import tempfile
import threading
import traceback

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Platewise'
PORT = 8765


def available():
    with socket.socket() as sock:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind(('127.0.0.1', PORT))
        except OSError as exc:
            raise RuntimeError('Local port 8765 unavailable. Close other Platewise sessions and retry.') from exc


def verify():
    for record in (ROOT/'files.sha256').read_text(encoding='utf8').splitlines():
        expected, name = record.split('  ', 1)
        with (ROOT/name).open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
                raise RuntimeError('Damaged file '+name)


def folder_summary():
    print('Current program folder:',ROOT)
    print('Keep this data folder for jobs, watchlists and training:',DATA)
    print('Queue diagnostic log:',DATA/'queue.log')
    for prefix,description in [('PWOld','Previous program backup'),('PWNew','Setup staging folder')]:
        try:
            for path in ROOT.parent.glob(prefix+'*'):
                if path.name[len(prefix):].isdigit() and path.is_dir() and (path/'user_windows.py').is_file():
                    print(description+':',path)
        except OSError:
            print('Could not inspect optional setup folders.')


def check():
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA/'setup-check.log').open('w', encoding='utf8') as log:
        def step(msg):
            print(msg, file=log, flush=True)
        try:
            step('Checking data storage and loopback port 8765')
            with tempfile.TemporaryFile(dir=DATA) as probe:
                probe.write(b'Platewise')
            available()
            step('Checking installed file hashes')
            verify()
            step('Loading local C++ libraries')
            if sys.platform == 'win32':
                for name in ('vcruntime140','vcruntime140_1','msvcp140','msvcp140_1'):
                    ctypes.WinDLL(str(ROOT/'.venv'/(name+'.dll')))
            step('Testing libraries, recognition models and sample plate detection')
            runpy.run_path(str(ROOT/'offline_check.py'))
            step('Passed')
        except Exception:
            traceback.print_exc(file=log)
            raise


def main():
    os.chdir(ROOT)
    os.environ['PLATEWISE_DATA'] = str(DATA)
    for key in ('PLATEWISE_ORIGIN','PLATEWISE_ADMINS'):
        os.environ.pop(key, None)
    if sys.argv[1:] == ['--check']:
        folder_summary()
        check()
        return
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(None, 0, r'Local\PlatewiseUserApp_v1')
    if not handle or ctypes.get_last_error() == 183:
        raise RuntimeError('Platewise is already running or being removed.')
    available()
    threading.Thread(target=runpy.run_path, args=(str(ROOT/'open_local.py'),), daemon=True).start()
    runpy.run_path(str(ROOT/'server.py'), run_name='__main__')


if __name__ == '__main__':
    main()
