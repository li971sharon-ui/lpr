from pathlib import Path
import shutil
root=Path('.bench/windows')
py=root/'.venv'
assert (py/'python.exe').is_file()
(py/'python312._pth').write_text('python312.zip\n.\nLib/site-packages\n..\nimport site\n')
for name in 'server safety retention pipeline media decode_video watchlist report learning vision recovery restoration tracks plate_layout scripts_ocr regional regional_data optics intensive'.split():
    shutil.copy(name+'.py',root)
for name in ['launch.cmd','open_local.py','offline_check.py']:
    shutil.copy(Path('deploy')/name,root)
for name in ['models','static']:
    shutil.copytree(name,py/'plate-models' if name=='models' else root/name,dirs_exist_ok=True)
with open('.bench/remove.nsh','w') as out:
    for p in sorted(root.rglob('*'),key=lambda x:-len(x.parts)):
        rel=str(p.relative_to(root)).replace('/','\\').replace('$','$$')
        print(('RMDir' if p.is_dir() else 'Delete /REBOOTOK')+' "$INSTDIR\\'+rel+'"',file=out)
