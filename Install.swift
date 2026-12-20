import Foundation
import CryptoKit
import Darwin

struct SetupIssue: Error, CustomStringConvertible {
    let description:String
    init(_ text:String){ description=text }
}
let fm = FileManager.default
let resources = Bundle.main.resourceURL!.appendingPathComponent("Kit",isDirectory:true)
let home = URL(fileURLWithPath:ProcessInfo.processInfo.environment["HOME"] ?? NSHomeDirectory(), isDirectory:true).standardizedFileURL
let root = home.appendingPathComponent(".local/share/python-envs/open-darts-2.1.0-arm64")
let versions = root.appendingPathComponent("versions")
let active = root.appendingPathComponent("current")
let examples = home.appendingPathComponent("Open-DARTS")
let progressPath = root.appendingPathComponent("progress")
let logPath = root.appendingPathComponent("setup.log")
let pythonPath = active.appendingPathComponent("python/bin/python3.11")
let archiveSHA="768f05cf200273bbdda9a5955a5a6892a4b22f2a0b1e4b0a9160f5c7fce86816"
let pythonSHA="ca2aa0df94c15d303d5fc924ec4c5630d56691ed0bad79553ecc108b0cf17cdb"
let pythonURL="https://github.com/astral-sh/python-build-standalone/releases/download/20260901/cpython-3.11.16%2B20260901-aarch64-apple-darwin-install_only_stripped.tar.gz"

func exists(_ url:URL)->Bool {var v=stat();return lstat(url.path,&v)==0}
func ordinary(_ url:URL)->Bool {
    var v=stat()
    return lstat(url.path,&v)==0 && v.st_mode & S_IFMT == S_IFREG
}
func owned(_ folder:URL,make:Bool=true)throws {
    if make && !exists(folder) {try fm.createDirectory(at:folder,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])}
    var v=stat()
    guard lstat(folder.path,&v)==0, v.st_uid==getuid(),v.st_mode & S_IFMT == S_IFDIR,v.st_mode & 0o022 == 0 else{throw SetupIssue("folder")}
}
func hash(_ url:URL)throws->String{
    guard ordinary(url) else{throw SetupIssue("integrity")}
    let f=try FileHandle(forReadingFrom:url)
    defer{try? f.close()}
    var h=SHA256()
    while let d=try f.read(upToCount:1024*1024),!d.isEmpty{h.update(data:d)}
    return h.finalize().map{String(format:"%02x",$0)}.joined()
}
func manifest()throws {
    let file=resources.appendingPathComponent("index.json")
    guard try hash(file)==kitDigest else{throw SetupIssue("integrity")}
    let files=try JSONDecoder().decode([String:String].self,from:Data(contentsOf:file))
    var actual=Set<String>()
    guard let items=fm.enumerator(atPath:resources.path) else{throw SetupIssue("integrity")}
    for case let key as String in items where key != "index.json" {
        let u=resources.appendingPathComponent(key)
        let v=try u.resourceValues(forKeys:[.isDirectoryKey,.isSymbolicLinkKey])
        guard v.isSymbolicLink != true else{throw SetupIssue("integrity")}
        if v.isDirectory==true{continue}
        guard files[key] != nil,try hash(u)==files[key] else{throw SetupIssue("integrity")}
        actual.insert(key)
    }
    guard actual==Set(files.keys) else{throw SetupIssue("integrity")}
}
struct Record:Codable {
    let id:String
    let kit:String
    let workspace:String
    let python:String
    let version:String
    var folder:URL {versions.appendingPathComponent(id)}
    var project:URL {examples.appendingPathComponent(workspace)}
    static func read()->Record? {
        guard let link=try? fm.destinationOfSymbolicLink(atPath:active.path),link.hasPrefix("versions/"),
              let id=UUID(uuidString:String(link.dropFirst("versions/".count))),
              link=="versions/"+id.uuidString.lowercased() else{return nil}
        let f=root.appendingPathComponent(link).appendingPathComponent("receipt.json")
        guard ordinary(f),let data=try? Data(contentsOf:f),data.count<4096,
              let v=try? JSONDecoder().decode(Record.self,from:data),
              v.id==id.uuidString.lowercased(),v.version=="2.1.0",v.python==pythonSHA,
              v.workspace=="2.1.0" || v.workspace=="2.1.0-"+v.id else{return nil}
        return v
    }
}
final class Setup {
    var stage="check"
    private var log:FileHandle?
    private var progress:(Int,String,String)->Void
    init(_ update:@escaping(Int,String,String)->Void){progress=update}
    private func note(_ n:Int,_ tag:String) {
        stage=tag
        progress(n,tag,"")
        log?.write(Data(("\n["+String(n)+"%] "+tag+"\n").utf8))
    }
    func invoke(_ path:String,_ args:[String],_ folder:URL,_ limit:Int,_ code:String)throws{
        let p=Process()
        p.executableURL=URL(fileURLWithPath:path);p.arguments=args;p.currentDirectoryURL=folder
        let tmp=folder.appendingPathComponent(".work-"+UUID().uuidString)
        try fm.createDirectory(at:tmp,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
        defer{try? fm.removeItem(at:tmp)}
        p.environment=["HOME":tmp.path,"PATH":"/usr/bin:/bin:/usr/sbin:/sbin","TMPDIR":tmp.path,
                       "LANG":"en_US.UTF-8","PYTHONNOUSERSITE":"1","MPLBACKEND":"Agg",
                       "OPENBLAS_NUM_THREADS":"1","VECLIB_MAXIMUM_THREADS":"1","OMP_NUM_THREADS":"2",
                       "NUMBA_CACHE_DIR":tmp.appendingPathComponent("numba").path,
                       "MPLCONFIGDIR":tmp.appendingPathComponent("mpl").path,"PYTHONDONTWRITEBYTECODE":"1"]
        p.standardInput=FileHandle.nullDevice;p.standardOutput=log;p.standardError=log
        try p.run()
        let deadline=Date().addingTimeInterval(TimeInterval(limit))
        var previous=""
        while p.isRunning {
            if Date()>deadline {p.terminate();p.waitUntilExit();throw SetupIssue("timeout")}
            if ordinary(progressPath),let raw=try? String(contentsOf:progressPath,encoding:.utf8),raw != previous{
                let bits=raw.components(separatedBy:"\n")
                if bits.count>=3,let i=Int(bits[0]) {progress(i,bits[1],bits[2]);stage=bits[1]}
                previous=raw
            }
            Thread.sleep(forTimeInterval:0.16)
        }
        p.waitUntilExit()
        guard p.terminationReason == .exit,p.terminationStatus==0 else{throw SetupIssue(code=="worker" ? stage:code)}
    }
    func run(checkOnly:Bool=false,repair:Bool=false)throws->Record{
        guard getuid() != 0,home.path.hasPrefix("/"),home.path != "/" else{throw SetupIssue("folder")}
        #if !arch(arm64)
        throw SetupIssue("architecture")
        #endif
        guard ProcessInfo.processInfo.operatingSystemVersion.majorVersion>=14 else{throw SetupIssue("architecture")}
        note(1,"check")
        try manifest()
        if checkOnly && !exists(root){throw SetupIssue("missing")}
        try owned(root)
        let lock=root.appendingPathComponent(".setup.lock")
        let fd=open(lock.path,O_CREAT|O_NOFOLLOW|O_RDWR,0o600)
        guard fd>=0 else{throw SetupIssue("folder")}
        defer{close(fd)}
        guard flock(fd,LOCK_EX|LOCK_NB)==0 else{throw SetupIssue("locked")}
        if exists(progressPath){guard ordinary(progressPath) else{throw SetupIssue("folder")};try fm.removeItem(at:progressPath)}
        defer{try? fm.removeItem(at:progressPath)}
        try Data().write(to:logPath,options:.atomic)
        log=try FileHandle(forWritingTo:logPath)
        defer{try? log?.close();log=nil}
        let prior=Record.read()
        if exists(active) && prior==nil{throw SetupIssue("occupied")}
        try owned(versions)
        if let old=prior,old.kit==kitDigest,!repair {
            try owned(old.folder,make:false)
            guard (try? hash(old.folder.appendingPathComponent("python/bin/python3.11")))==pythonSHA else{throw SetupIssue("damaged")}
            note(72,"verify")
            try invoke(old.folder.appendingPathComponent("python/bin/python3.11").path,["-IB",resources.appendingPathComponent("install.py").path,"verify"],old.folder,900,"worker")
            note(100,"ready")
            return old
        }
        if checkOnly {throw SetupIssue("missing")}
        let fs=try fm.attributesOfFileSystem(forPath:root.path)
        if let free=fs[.systemFreeSize] as? NSNumber,free.int64Value<3_000_000_000{throw SetupIssue("space")}
        let id=UUID().uuidString.lowercased()
        let stageRoot=versions.appendingPathComponent(id)
        let cache=root.appendingPathComponent("downloads")
        try owned(cache)
        let py=cache.appendingPathComponent("py311.tgz")
        try fm.createDirectory(at:stageRoot,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
        var committed=false
        let pending=root.appendingPathComponent(".current-"+id)
        defer{
            if !committed {try? fm.removeItem(at:stageRoot)}
            if exists(pending){try? fm.removeItem(at:pending)}
        }
        note(4,"python")
        if (try? hash(py)) != archiveSHA {
            if exists(py){guard ordinary(py) else{throw SetupIssue("folder")};try fm.removeItem(at:py)}
            let tmp=stageRoot.appendingPathComponent("python.part")
            try invoke("/usr/bin/curl",["-q","--fail","--silent","--show-error","--location","--proto","=https","--proto-redir","=https","--retry","2","--max-filesize","26961472","--connect-timeout","20","--max-time","240","-o",tmp.path,pythonURL],stageRoot,800,"network")
            guard try hash(tmp)==archiveSHA else{throw SetupIssue("integrity")}
            try fm.moveItem(at:tmp,to:py)
        }
        note(10,"extract")
        try invoke("/usr/bin/tar",["-xzf",py.path,"-C",stageRoot.path],stageRoot,150,"extract")
        let interpreter=stageRoot.appendingPathComponent("python/bin/python3.11")
        guard try hash(interpreter)==pythonSHA else{throw SetupIssue("integrity")}
        note(13,"packages")
        try invoke(interpreter.path,["-IB",resources.appendingPathComponent("install.py").path,"install"],stageRoot,1800,"worker")
        note(97,"save")
        try owned(examples)
        let label=exists(examples.appendingPathComponent("2.1.0")) ? "2.1.0-"+id:"2.1.0"
        let record=Record(id:id,kit:kitDigest,workspace:label,python:pythonSHA,version:"2.1.0")
        let project=examples.appendingPathComponent(".workspace-"+id)
        try fm.createDirectory(at:project,withIntermediateDirectories:false,attributes:[.posixPermissions:0o700])
        defer{if exists(project){try? fm.removeItem(at:project)}}
        let original=resources.appendingPathComponent("Examples")
        for f in try fm.contentsOfDirectory(at:original,includingPropertiesForKeys:nil){
            try fm.copyItem(at:f,to:project.appendingPathComponent(f.lastPathComponent))
        }
        let outputs=project.appendingPathComponent("outputs")
        try owned(outputs)
        try fm.copyItem(at:stageRoot.appendingPathComponent("test"),to:outputs.appendingPathComponent("two_phase_example"))
        try JSONEncoder().encode(record).write(to:stageRoot.appendingPathComponent("receipt.json"),options:.withoutOverwriting)
        try fm.createSymbolicLink(atPath:pending.path,withDestinationPath:"versions/"+id)
        guard !exists(record.project),renamex_np(project.path,record.project.path,UInt32(RENAME_EXCL))==0 else{throw SetupIssue("folder")}
        guard Record.read()?.id==prior?.id, (prior != nil ? rename(pending.path,active.path) : renamex_np(pending.path,active.path,UInt32(RENAME_EXCL)))==0 else{
            try? fm.moveItem(at:record.project,to:project)
            throw SetupIssue("occupied")
        }
        committed=true
        // Remove only verified downloads known to this kit after a successful activation.
        if let data=try? Data(contentsOf:resources.appendingPathComponent("downloads.json")),
           let dict=try? JSONSerialization.jsonObject(with:data) as? [String:Any],
           let rows=dict["wheels"] as? [[String:Any]]{
            for row in rows{
                if let name=row["filename"] as? String,let sum=row["sha256"] as? String{
                    let u=cache.appendingPathComponent(name)
                    if (try? hash(u))==sum{try? fm.removeItem(at:u)}
                }
            }
        }
        if (try? hash(py))==archiveSHA{try? fm.removeItem(at:py)}
        _=rmdir(cache.path)
        note(100,"ready")
        return record
    }
}
