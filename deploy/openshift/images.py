"""Extract digest-preserving Linux amd64 OCI archives from the verified Linux kit."""
import hashlib,io,json,sys,tarfile
from pathlib import Path
src,out=map(Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
names={'platewise-offline':'app','caddy':'gateway','oauth2-proxy':'identity'}
records={}
def add(t,name,b):
    info=tarfile.TarInfo(name)
    info.size=len(b)
    t.addfile(info,io.BytesIO(b))
for k in ('app','directory'):
    with tarfile.open(src/(k+'.tar.gz')) as t:
        def read(d):
            path='blobs/'+d['digest'].replace(':','/')
            b=t.extractfile(path).read()
            assert len(b)==d['size'] and 'sha256:'+hashlib.sha256(b).hexdigest()==d['digest']
            return path,b
        for d in json.load(t.extractfile('index.json'))['manifests']:
            ref=d['annotations'].get('io.containerd.image.name','')
            key=names.get(ref.split('/')[-1].split(':')[0])
            if not key:continue
            _,b=read(d)
            m=json.loads(b)
            c=json.loads(read(m['config'])[1])
            assert (c['os'],c['architecture'])==('linux','amd64')
            print(key,m['layers'][0]['mediaType'],c['config'].get('Cmd'))
            d['annotations']={'org.opencontainers.image.ref.name':key}
            with tarfile.open(out/(key+'.oci.tar'),'w') as w:
                add(w,'oci-layout',b'{"imageLayoutVersion":"1.0.0"}')
                add(w,'index.json',json.dumps(dict(schemaVersion=2,manifests=[d])).encode())
                for obj in [d,m['config']]+m['layers']:add(w,*read(obj))
            records[key]=(ref,d['digest'])
assert set(records)==set(names.values())
(out/'images.tsv').write_text(''.join(f'{k}\t{ref}\t{digest}\n' for k,(ref,digest) in sorted(records.items())))
