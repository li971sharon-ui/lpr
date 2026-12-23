"""Separate Latin-script evaluation scenes. Verify every file against the public Git index."""
from fetch_benchmark import rev,root
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,subprocess
from pathlib import Path
from urllib.parse import quote

def get(entry):
    path=entry['path']
    dest=root/'br'/Path(path).name
    if dest.exists():
        data=dest.read_bytes()
    else:
        data=subprocess.check_output(['curl','-fsSL','--max-time','45','--max-filesize','10000000','--retry','3',
             'https://raw.githubusercontent.com/openalpr/benchmarks/'+rev+'/'+quote(path)])
    if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=entry['sha']:
        raise ValueError('Git checksum mismatch')
    dest.write_bytes(data)

if __name__=='__main__':
    (root/'br').mkdir(exist_ok=True)
    files=[i for i in json.loads((root/'index.json').read_text())['tree'] if i['path'].startswith('endtoend/br/') and i['path'].endswith(('.jpg','.txt'))]
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(get,files))
