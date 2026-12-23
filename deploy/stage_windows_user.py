"""Prepare isolated user-mode build from the staged Windows CPython and wheel tree."""
from pathlib import Path
import hashlib
import shutil
import subprocess

base=Path('.bench')
root=base/'windows-user'
if root.exists():
    raise SystemExit('Use a fresh staging directory.')
py=root/'.venv'
shutil.copytree(base/'windows'/'.venv', py, ignore=shutil.ignore_patterns('.lock','__pycache__','plate-models'))
shutil.copytree('models',py/'plate-models')
shutil.copytree('static',root/'static')
for name in 'server safety retention pipeline media decode_video watchlist report learning vision recovery restoration tracks plate_layout scripts_ocr regional regional_data optics intensive'.split():
    shutil.copy(name+'.py',root)
for name in ['user_windows.py','open_local.py','offline_check.py']:
    shutil.copy(Path('deploy')/name,root)
for name in ['concrt140','msvcp140','msvcp140_1','msvcp140_2','msvcp140_atomic_wait','msvcp140_codecvt_ids','vcruntime140','vcruntime140_1','vcruntime140_threads']:
    dest=py/(name+'.dll')
    dest.unlink(missing_ok=True)
    shutil.copyfile(base/'vcdll'/(name+'.dll_amd64'),dest)
for cmd,flag in [('Launch',''),('Check',' --check')]:
    (root/(cmd+'.cmd')).write_text('@echo off\ncd /d "%~dp0"\n".venv\\python.exe" -X utf8 -B user_windows.py'+flag+'\n'+('pause\n' if flag else 'if errorlevel 1 pause\n'),newline='\r\n')
paths=sorted(p for p in root.rglob('*') if p.is_file())
with (root/'files.sha256').open('w',encoding='utf8') as out:
    for p in paths:
        with p.open('rb') as f:
            print(hashlib.file_digest(f,'sha256').hexdigest()+'  '+p.relative_to(root).as_posix(),file=out)
with (base/'user-remove.nsh').open('w') as out:
    for p in sorted(root.rglob('*'),key=lambda x:-len(x.parts)):
        rel=str(p.relative_to(root)).replace('/','\\').replace('$','$$')
        print(('RMDir' if p.is_dir() else 'Delete')+' "$INSTDIR\\'+rel+'"',file=out)
print('Longest relative filename',max(len(str(p.relative_to(root))) for p in paths))
