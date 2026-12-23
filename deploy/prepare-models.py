"""Stage verified weights without copying any platform-specific Python packages."""
from pathlib import Path
import shutil,hashlib,sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import vision,scripts_ocr
dest=root/'models'
dest.mkdir(exist_ok=True)
for name,sha in {**vision.DIGESTS,**{'arabic.'+k:v for k,v in scripts_ocr.CHECKSUMS.items()}}.items():
    source=vision.MODELS/name
    if hashlib.sha256(source.read_bytes()).hexdigest()!=sha:
        raise RuntimeError('Verify '+name)
    shutil.copyfile(source,dest/name)
