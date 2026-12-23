"""Build a portable source and model bundle from an allowlist. No operator data."""
import zipfile
import hashlib
from pathlib import Path

names = ['OFFLINE.md', 'deploy/linux/stack.sh', 'deploy/linux/uninstall.sh', 'deploy/linux/install.sh', 'deploy/linux/check.sh', 'deploy/linux/platewise-engine.service', 'deploy/stage_windows.py', 'deploy/windows.nsi', 'deploy/launch.cmd', 'deploy/open_local.py', 'deploy/offline_check.py'] + ['intensive.py','compare_intensive.py','intensive-results.json','INTENSIVE.md','test_intensive.py','optics.py','train_optics.py','train_layout.py','compare_optics.py','optics-results.json','OPTICS.md',
 'models/eg-layout.onnx','models/eg-optics.onnx','models/ir-optics.onnx',
 'regional.py','regional_data.py','train_regional.py','regional_stress.py','regional_benchmark.py',
 'regional_video.py','regional_scenes.py','regional-scenes.json','test_regional.py','regional-eg.json','regional-ir.json','regional-video.json','REGIONAL.md',
 'models/eg.onnx','models/ir.onnx','models/eg-difficult.onnx','models/ir-difficult.onnx',
 'restoration.py','compare_recovery.py','fetch_validation.py','evaluate_clip.py',
 'recovery-eu.json','recovery-br.json','clip-results.json','test_restoration.py','ACTIVE_DIRECTORY.md',
 'deploy/active_directory.py','deploy/directory.example.json','deploy/adfs-ca.yml','deploy/ldaps.yml','deploy/Caddyfile.ldaps',
 '.dockerignore','Dockerfile','README.md','SRS.md','BENCHMARK.md','DEPLOYMENT.md',
 'architecture.html','project-gantt.html','plate-recovery-research.md',
 'benchmark-baseline.json','benchmark-results.json','benchmark-arabic.json','workload-results.json',
 'static/app.js','static/index.html','static/training.js','static/style.css','static/print.js','static/car.jpg',
 'deploy/Caddyfile','deploy/compose.yml','deploy/install.ps1','deploy/install.sh','deploy/start.cmd',
 'deploy/start.sh','deploy/windows-test.ps1','deploy/site.env.example','deploy/platewise.service',
 'deploy/prepare-models.py','lines.swift','vision.py','tracks.py','server.py','watchlist.py','learning.py',
 'media.py','pipeline.py','recovery.py','report.py','scripts_ocr.py','decode_video.py','benchmark.py',
 'fetch_benchmark.py','benchmark_arabic.py','workload.py','requirements.txt','scripts-requirements.txt',
 'vision-requirements.txt','test_media.py','test_workflow.py','test_deployment.py','test_jobs.py',
 'test_recovery.py','models/arabic.yml','models/arabic.onnx','models/cct_s_v2_global.onnx',
 'models/yolo-v9-s-608-license-plates-end2end.onnx','package_release.py']
names += ['safety.py','retention.py','cluster.py','test_safety.py','test_cluster.py','test_performance.py','deploy/build_user.py','deploy/test_user.sh',
          'deploy/test_windows_user.py','deploy/windows_user.nsi','deploy/stage_windows_user.py',
          'deploy/user_windows.py','LINUX-USER.md','WINDOWS-USER.md']
names += ['deploy/linux-user/'+name+'.sh' for name in ('check','install','start','uninstall')]
release=Path('Platewise-Release')
def source(name):
    p=Path(name)
    if not p.is_file() and p.suffix in ('.md','.html'):
        folder={'WINDOWS-USER.md':'01-Windows','LINUX-USER.md':'02-Linux'}.get(name,'05-Reference')
        return release/folder/name
    return p
archive=(release/'06-Source' if release.is_dir() else Path('.'))/'Platewise.zip'
archive.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as bundle:
    for name in names:
        bundle.write(source(name),'Platewise/'+name)
    bundle.writestr('Platewise/SHA256SUMS',''.join(hashlib.sha256(source(n).read_bytes()).hexdigest()+'  '+n+'\n' for n in names))
with zipfile.ZipFile(archive) as bundle:
    assert bundle.testzip() is None
    print(len(bundle.namelist()),archive.stat().st_size,hashlib.sha256(archive.read_bytes()).hexdigest())
