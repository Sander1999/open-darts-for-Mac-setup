"""Package the locally compiled native components for macOS arm64."""
from pathlib import Path
import subprocess,sys,os,json,hashlib,zipfile,shutil,re
root=Path.cwd()
py=root/"pbs/python/bin/python3.11"
output=root/"Kit/Native"
output.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,MACOSX_DEPLOYMENT_TARGET="14.0",PYTHONDONTWRITEBYTECODE="1")
sources=[root/"build"/s for s in ("dependencies/opm_cpg","dependencies/darts-flash","open-darts")]
for part in (sources[0]/"opmcpg",sources[1]/"dartsflash",sources[2]/"darts"):
 for f in [*part.rglob("*.so"),*part.rglob("*.dylib")]:
  assert subprocess.check_output(["/usr/bin/lipo","-archs",f],text=True).strip()=="arm64",f
  libs=subprocess.check_output(["/usr/bin/otool","-L",f],text=True)
  for line in libs.splitlines()[1:]:
   assert line.strip().startswith(("/usr/lib/","/System/Library/","@loader_path/","@rpath/")),line
  info=subprocess.check_output(["/usr/bin/otool","-l",f],text=True)
  assert all(float(s)<=14 for s in re.findall(r"minos (\d+\.\d+)",info))
  paths=re.findall(r"\bpath (.+?) \(offset",info)
  assert all(x.startswith("@loader_path") for x in paths),paths
  # Upstream conda-forge has embedded /Users/runner paths in assertion messages.
  # Preserve the exact pinned dylib, including its original ad hoc signature.
  if f.name=="libomp.dylib":
   assert hashlib.sha256(f.read_bytes()).hexdigest()=="fded49a0da6612b0ea3d44ef940f55c732723f4d615169d7715008deef939716"
   subprocess.run(["/usr/bin/codesign","--verify","--strict",f],check=True)
   continue
  for x in (b"/Users/",b"/opt/homebrew",b"MacBook-Air-",b"MacBook-Pro-"):
   if x in f.read_bytes():raise RuntimeError("Host-specific metadata in "+f.name)
  subprocess.run(["/usr/bin/codesign","--force","--sign","-","--timestamp=none",f],check=True)
  subprocess.run(["/usr/bin/codesign","--verify","--strict",f],check=True)
  print(f.name,paths)
# Keep the CMake tree and third-party test packages out of setuptools discovery.
import tempfile
with tempfile.TemporaryDirectory(dir=root) as tmp:
 clean=Path(tmp)/"opm"
 shutil.copytree(sources[0]/"opmcpg",clean/"opmcpg")
 for name in ("setup.py","pyproject.toml","LICENSE","README.md"):shutil.copyfile(sources[0]/name,clean/name)
 for folder in (clean,*sources[1:]):
  subprocess.run([py,"-IB","-m","pip","--isolated","--no-cache-dir","--disable-pip-version-check","wheel",
                 "--no-build-isolation","--no-index","--no-deps","-w",output,folder],check=True,env=env)
rows=[]
for file in sorted(output.glob("*.whl")):
 with zipfile.ZipFile(file) as z:
  assert z.testzip() is None
  assert any("license" in s.lower() for s in z.namelist())
  assert not any("build/" in s or "thirdparty/" in s or s.endswith((".o",".pyc")) for s in z.namelist())
  libs=[s for s in z.namelist() if s.endswith((".so",".dylib"))]
  print(file.name,libs)
  assert len(libs)==(7 if file.name.startswith('open_darts-') else 1)
  name,v,*_=file.name.split('-')
  assert file.name.endswith('cp311-cp311-macosx_14_0_arm64.whl')
  rows.append(dict(name=name.replace('_','-'),version=v,filename=file.name,size=file.stat().st_size,sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
assert len(rows)==3
(root/"Kit/native.json").write_text(json.dumps(rows,indent=2)+"\n")
