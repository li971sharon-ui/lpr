"""Build an offline user archive from a staged standalone runtime and Linux libraries."""
from pathlib import Path
import hashlib,sys,tarfile
stage=Path('.bench')
runtime=next((stage/'user-python').glob('cpython-3.12.*-linux-x86_64-gnu'))
libs=stage/'user-libs'
kit=stage/'kit-user'
kit.mkdir(exist_ok=True)
def clean(t):
    if '__pycache__' in t.name or t.name.endswith('.pyc'): return None
    if '/site-packages/pip' in t.name:return None
    t.uid=t.gid=0
    t.uname=t.gname=''
    t.mode=0o700 if t.isdir() or t.mode&0o111 else 0o600
    return t
with tarfile.open(kit/'runtime.tar.gz','w:gz',compresslevel=3) as out:
    for part in ['bin/python3.12','lib','BUILD']:
        out.add(runtime/part,'.venv/'+part,filter=clean)
    out.add(libs/'site-packages','.venv/lib/python3.12/site-packages',filter=clean)
    for p in libs.iterdir():
        if p.name!='site-packages':out.add(p,'support/'+p.name,filter=clean)
    for p in sorted(Path('models').iterdir()):
        if p.suffix in {'.onnx','.yml','.txt'}:out.add(p,'.venv/plate-models/'+p.name,filter=clean)
    for name in 'server safety retention pipeline media decode_video watchlist report learning vision recovery restoration tracks plate_layout scripts_ocr regional regional_data optics intensive'.split():
        out.add(name+'.py',filter=clean)
    for f in ['compare.html','compare.js','workbooks.js','app.js','index.html','training.js','style.css','print.js','car.jpg','platewise.ico']:
        out.add('static/'+f,filter=clean)
    for name in ['offline_check.py','open_local.py']:
        out.add('deploy/'+name,name,filter=clean)
    # Linux menus need PNG. Reuse Pillow from the staged libraries.
    sys.path.insert(0,str(libs/'site-packages'))
    from PIL import Image
    icon=stage/'platewise.png'
    Image.open('static/platewise.ico').convert('RGBA').save(icon)
    out.add(icon,'static/platewise.png',filter=clean)
import shutil
for item in Path('deploy/linux-user').glob('*.sh'):
    shutil.copy(item,kit/item.name)
guide=Path('LINUX-USER.md')
shutil.copy(guide if guide.is_file() else Path('Platewise-Release/02-Linux/LINUX-USER.md'),kit/'README.md')
def checksum(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()+'  '+path.name+'\n'
version=Path(__file__).with_name('VERSION').read_text().strip()
(kit/'VERSION').write_text(version+'\n')
parts=[kit/n for n in ['VERSION','runtime.tar.gz','check.sh','install.sh','start.sh','uninstall.sh','README.md']]
manifest=kit/'SHA256SUMS'
manifest.write_text(''.join(map(checksum,parts)))
target=Path(f'Platewise-Linux-User-v{version}-x64.tar')
with tarfile.open(target,'w') as out:
    for p in parts+[manifest]:
        out.add(p,'Platewise-Linux-User/'+p.name,filter=clean)
target.with_suffix('.tar.sha256').write_text(checksum(target))
