from pathlib import Path
import hashlib,json,subprocess,shutil,sys,os,zipfile
root=Path(__file__).resolve().parent
kit=root/"Kit"
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
dest=Path(sys.argv[1]).absolute()
qa="--qa" in sys.argv
bundle=dest/'open-DARTS Setup.app'
contents=bundle/'Contents'
exe=contents/'MacOS'/'DartsSetup'
exe.parent.mkdir(parents=True,exist_ok=False)
rs=contents/'Resources'
files=rs/'Kit'
def run(*cmd):subprocess.run(cmd,cwd=root,check=True)
shutil.copytree(kit,files,ignore=shutil.ignore_patterns('__pycache__','.DS_Store','*.pyc','.git'))
shutil.copyfile(root/'Info.plist',contents/'Info.plist')
shutil.copyfile(root/'AppIcon.icns',rs/'AppIcon.icns')
checks={}
for f in sorted(files.rglob('*')):
 if not f.is_file():continue
 assert not f.is_symlink() and f.suffix not in {'.pem','.pdf','.docx','.rtf','.pages','.log','.pkl','.npy'}
 checks[f.relative_to(files).as_posix()]=sha(f)
idx=files/'index.json'
assert not idx.exists()
for name in ['install.py','Examples/run_example.py','native.json','one-day.json','downloads.json','About.txt','check.py']:
 assert name in checks,name
for row in json.loads((files/'native.json').read_text()):
 assert checks['Native/'+row['filename']]==row['sha256']
idx.write_text(json.dumps(checks,indent=2,sort_keys=True)+'\n')
identity=dest/'Identity.swift'
identity.write_text('let kitDigest="'+sha(idx)+'"\n')
args=['/usr/bin/xcrun','swiftc','-swift-version','5','-j','3','-target','arm64-apple-macosx14.0','-module-cache-path',root/'swiftcheck','-framework','AppKit','-framework','CryptoKit']
args+=(['-DQA','Inspect.swift'] if qa else ['-O','-whole-module-optimization'])
run(*args,"Install.swift","Window.swift",identity,"main.swift",'-o',exe)
identity.unlink()
run('/usr/bin/codesign','--force','--sign','-','--timestamp=none',bundle)
run('/usr/bin/codesign','--verify','--strict',bundle)
if not qa:
 archive=dest/"open-DARTS-2.1.0-Apple-Silicon.zip"
 run('/usr/bin/ditto','-c','-k','--keepParent',bundle,archive)
 with zipfile.ZipFile(archive) as z:assert z.testzip() is None
 print(archive,sha(archive),archive.stat().st_size)
print('Index',sha(idx))
