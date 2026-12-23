"""Retrieve only the pinned public EU still-image benchmark. No user data is sent."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import re
import subprocess

rev='9790ed20d475be1e940a7e2a3f492a97c2ebed9b'
root=Path('.bench')
root.mkdir(exist_ok=True)
def fetch(name):
    assert re.fullmatch(r'(eu|test_)[0-9]+[.](jpg|txt)', name)
    file=root/name
    if file.exists():
        return
    url=f'https://raw.githubusercontent.com/openalpr/benchmarks/{rev}/endtoend/eu/{name}'
    tmp=file.with_suffix(file.suffix+'.part')
    subprocess.run(['curl','-fsSL','--retry','2','--max-filesize','8000000','--max-time','30',url,'-o',tmp],check=True)
    tmp.replace(file)
if __name__=='__main__':
    subprocess.run(['curl','-fsSL','--max-time','30',f'https://api.github.com/repos/openalpr/benchmarks/git/trees/{rev}?recursive=1','-o',root/'index.json'],check=True)
    names=[Path(i['path']).name for i in json.loads((root/'index.json').read_text())['tree'] if i['path'].startswith('endtoend/eu/')]
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(fetch,names))
