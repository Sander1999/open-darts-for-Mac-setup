"""Private installation worker. Executed by the verified CPython in a new generation."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from importlib import metadata
from pathlib import Path
from urllib.parse import urlsplit
import hashlib, json, os, platform, re, shutil, subprocess, sys, tempfile, uuid

KIT = Path(__file__).resolve().parent
LOCK = json.loads((KIT/"downloads.json").read_text())
NATIVE = json.loads((KIT/"native.json").read_text())
PY = Path(sys.executable)
GEN = PY.resolve().parents[2]
ROOT = GEN.parents[1]
CACHE = ROOT/"downloads"
PROGRESS = ROOT/"progress"
os.umask(0o077)

def report(pc, phase, detail=""):
    p = PROGRESS.with_name(".report-"+uuid.uuid4().hex)
    p.write_text(f"{pc}\n{phase}\n{detail}\n")
    p.replace(PROGRESS)
    print(f"[{pc}%] {phase} {detail}",flush=True)

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def validate(file, spec):
    return file.is_file() and not file.is_symlink() and file.stat().st_size==spec["size"] and sha(file)==spec["sha256"]

def acquire(spec):
    name = spec["filename"]
    link = urlsplit(spec["url"])
    if link.scheme!="https" or link.netloc!="files.pythonhosted.org" or not re.fullmatch(r"[\w.+-]+\.whl",name):
        raise ValueError("Invalid locked package name or source")
    dst=CACHE/name
    if validate(dst,spec):return dst
    if dst.is_symlink() or dst.is_dir():raise ValueError("Unexpected object in download cache")
    with tempfile.NamedTemporaryFile(prefix=".pkg-",dir=CACHE,delete=False) as f:
        tmp=Path(f.name)
    try:
        # PyPI's exact file URL. Do not follow redirects to a different source.
        subprocess.run(["/usr/bin/curl","-q","--fail","--silent","--show-error","--proto","=https",
                        "--retry","2","--connect-timeout","20","--max-time","360","--max-filesize",str(spec["size"]),
                        "--output",str(tmp),spec["url"]],check=True)
        if not validate(tmp,spec):raise ValueError("Download failed integrity check for "+name)
        tmp.replace(dst)
        return dst
    finally:
        tmp.unlink(missing_ok=True)

def execute(argv,timeout,folder):
    subprocess.run([str(PY),"-IB",*map(str,argv)],cwd=folder,check=True,timeout=timeout,stdin=subprocess.DEVNULL)

def install():
    report(14,"packages")
    needed=LOCK["wheels"]
    total=sum(x["size"] for x in needed)
    count=complete=0
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(acquire,item) for item in needed]
        try:
            for job in as_completed(futures):
                path=job.result()
                count+=1
                complete+=path.stat().st_size
                report(14+int(48*complete/total),"packages",f"{count} / {len(needed)}  ·  {path.name.split('-')[0]}")
        except BaseException:
            for job in futures:job.cancel()
            raise
    entries=[*( (CACHE/f["filename"],f) for f in needed),
             *( (KIT/"Native"/f["filename"],f) for f in NATIVE)]
    report(64,"install")
    # Absolute local wheels, digest-pinned, with no network or dependency fallback.
    with tempfile.TemporaryDirectory(dir=GEN) as place:
        requirements=Path(place)/"locked.txt"
        rows=[]
        for path, spec in entries:
            if not validate(path,spec):raise ValueError("Unexpected package "+path.name)
            rows.append(path.as_uri()+" --hash=sha256:"+spec["sha256"])
        requirements.write_text("\n".join(rows)+"\n")
        execute(["-m","pip","--isolated","--disable-pip-version-check","--no-cache-dir","--no-input","install",
                 "--only-binary=:all:","--no-index","--no-deps","--no-compile","--require-hashes","-r",requirements],600,place)

def verify(output):
    report(78,"dependencies")
    with tempfile.TemporaryDirectory(dir=GEN) as d:
        execute(["-m","pip","--isolated","--disable-pip-version-check","check"],100,d)
        for spec in LOCK["wheels"]+NATIVE:
            if metadata.version(spec["name"])!=spec["version"]:raise ValueError("Version mismatch "+spec["name"])
        report(83,"native")
        execute([KIT/"check.py"],150,d)
        report(88,"simulate")
        execute([KIT/"Examples"/"run_example.py","--out",output,"--reference",KIT/"one-day.json"],420,d)
        summary=json.loads((output/"verification.json").read_text())
        if summary["checked_values"]!=208 or summary["open_darts_version"]!="2.1.0":raise RuntimeError("Unexpected simulator result")
        report(96,"save")

def main():
    if not __debug__ or platform.system()!="Darwin" or platform.machine()!="arm64" or sys.version_info[:3]!=(3,11,16):
        raise RuntimeError("Native Apple silicon CPython 3.11.16 required")
    if len(sys.argv)!=2 or sys.argv[1] not in ("install","verify"):raise ValueError("Use open-DARTS Setup")
    if ROOT.name!="open-darts-2.1.0-arm64" or GEN.parent.name!="versions" or str(uuid.UUID(GEN.name))!=GEN.name:
        raise RuntimeError("Expected an isolated per-user release folder")
    if sys.argv[1]=="install":
        if (GEN/"receipt.json").exists():raise RuntimeError("Cannot install over an existing profile")
        install()
        verify(GEN/"test")
    else:
        with tempfile.TemporaryDirectory(dir=GEN) as tmp:
            verify(Path(tmp)/"test")

if __name__=="__main__":main()
