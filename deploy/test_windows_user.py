"""Offline audit of NSIS payload after 7zz extraction, without executing Windows binaries."""
import hashlib
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
import pefile
import user_windows as user

root=Path(sys.argv[1]).resolve()
stage=Path('.bench/windows-user')
user.ROOT=root
user.verify()
paths=[p.relative_to(stage) for p in stage.rglob('*') if p.is_file()]
deletes=set(Path('.bench/user-remove.nsh').read_text().splitlines())
for p in paths:
    assert (root/p).read_bytes()==(stage/p).read_bytes(),p
    assert 'Delete "$INSTDIR\\'+str(p).replace('/','\\')+'"' in deletes,p
assert not (root/'$PLUGINSDIR/vcredist.exe').exists()
print(len(paths),'payload files verified, removal entries accounted for')
version=Path(__file__).with_name('VERSION').read_text().strip()
for exe in (Path(f'Platewise-User-Setup-v{version}-x64.exe'),root/'Uninstall.exe'):
    installer=pefile.PE(str(exe),fast_load=True)
    installer.parse_data_directories(directories=[2])
    resource=next(r for r in installer.DIRECTORY_ENTRY_RESOURCE.entries if r.id==24)
    d=resource.directory.entries[0].directory.entries[0].data.struct
    xml=ET.fromstring(installer.get_data(d.OffsetToData,d.Size).rstrip(b'\0'))
    level=xml.find('.//{*}requestedExecutionLevel')
    assert level.get('level')=='asInvoker' and level.get('uiAccess','false')=='false'
    print('Manifest verified',level.attrib)
libraries={}
for p in paths:
    if p.suffix.lower() not in ('.dll','.pyd','.exe'):continue
    pe=pefile.PE(str(root/p),fast_load=True)
    assert pe.FILE_HEADER.Machine==34404,p
    pe.parse_data_directories(directories=[0,1,13])
    libraries[p.name.lower()]=pe
links=0
for n,pe in libraries.items():
    for kind in ['DIRECTORY_ENTRY_IMPORT','DIRECTORY_ENTRY_DELAY_IMPORT']:
        for dep in getattr(pe,kind,[]):
            name=dep.dll.decode().lower()
            if not name.startswith(('vcruntime','concrt','msvcp14','vcomp14')):continue
            dll=libraries[name]
            exports={sym.name for sym in dll.DIRECTORY_ENTRY_EXPORT.symbols}
            for sym in dep.imports:
                assert sym.name is None or sym.name in exports,(n,name,sym.name)
                links+=1
print(len(libraries),'x64 binaries checked,',links,'runtime imports resolved')
