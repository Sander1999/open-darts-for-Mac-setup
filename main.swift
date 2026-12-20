import AppKit
import Darwin

umask(0o077)
let args=Array(CommandLine.arguments.dropFirst())
if !args.isEmpty && !args[0].hasPrefix("-psn_"){
    guard args==["--check"] || args==["--install"] else{
        print("Usage: DartsSetup [--check | --install]")
        exit(2)
    }
    do{
        let record=try Setup {n,key,note in print(n,key,note);fflush(stdout)}.run(checkOnly:args[0]=="--check")
        print("open-DARTS \(record.version) ready\n\(pythonPath.path)\n\(record.project.path)")
    }catch{print("Setup failed",error,logPath.path);exit(1)}
    exit(0)
}
let app=NSApplication.shared
let controller=SetupWindow()
app.setActivationPolicy(.regular)
app.delegate=controller
app.run()
