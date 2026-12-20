"""Non-destructive checks of a built installer. Use only a disposable home."""
import sys, json, os, subprocess,tempfile,shutil,hashlib
from pathlib import Path
assert __debug__
exe=Path(sys.argv[1]).absolute()
assert exe.is_file() and exe.name=='DartsSetup'
with tempfile.TemporaryDirectory(prefix="Darts setup ") as tmp:
 home=Path(tmp)/'Üser with spaces'
 home.mkdir()
 root=home/'.local/share/python-envs/open-darts-2.1.0-arm64'
 def call(*args,expected=0,app=exe):
  res=subprocess.run([str(app),*args],capture_output=True,timeout=150,env={'HOME':str(home),'PATH':'/usr/bin:/bin','TMPDIR':str(home)})
  assert res.returncode==expected,(res.returncode,res.stdout,res.stderr)
  return res.stdout.decode('utf-8')
 assert "missing" in call("--check",expected=1)
 assert not root.exists()
 root.mkdir(parents=True)
 existing=root/"current"
 existing.mkdir()
 keep=existing/"prior-project"
 keep.write_text("unchanged")
 assert "occupied" in call("--install",expected=1)
 assert keep.read_text()=="unchanged"
 bundle=exe.parents[2]
 new=home/bundle.name
 shutil.copytree(bundle,new,symlinks=True)
 k=new/"Contents/Resources/Kit/Examples/run_example.py"
 k.write_text(k.read_text()+"\n# integrity fixture\n")
 assert 'integrity' in call('--check',expected=1,app=new/'Contents/MacOS/DartsSetup')
 assert keep.read_text()=="unchanged"
 assert call('--unknown',expected=2).startswith('Usage')
 print("PASS offline check on empty account, occupied destination, altered resource and invalid argument")
