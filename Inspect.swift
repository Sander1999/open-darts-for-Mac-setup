#if QA
import AppKit
@MainActor enum Inspect {
    static func start(_ c:SetupWindow){
        guard let path=ProcessInfo.processInfo.environment["DARTS_SETUP_QA"], path.hasPrefix("/private/tmp/"),home.resolvingSymlinksInPath().path.hasPrefix(URL(fileURLWithPath:path).resolvingSymlinksInPath().path+"/") else{exit(2)}
        let output=URL(fileURLWithPath:path)
        Task { @MainActor in
            do{
                @MainActor func capture(_ key:String)throws{
                    let v=c.view!
                    v.layoutSubtreeIfNeeded()
                    c.win.display()
                    guard let rep=v.bitmapImageRepForCachingDisplay(in:v.bounds)else{throw SetupIssue("snapshot")}
                    v.cacheDisplay(in:v.bounds,to:rep)
                    try rep.representation(using:.png,properties:[:])!.write(to:output.appendingPathComponent(key+".png"))
                    print("Screen",key)
                }
                try await Task.sleep(nanoseconds:500_000_000)
                c.dutch=false;c.win.appearance=NSAppearance(named:.aqua);c.render();try capture("start-en")
                c.flip();c.win.appearance=NSAppearance(named:.darkAqua);c.render();try capture("start-nl")
                if ProcessInfo.processInfo.environment["DARTS_PREVIEW"]=="1"{print("Initial view checked");NSApp.terminate(nil);return}
                c.mainButton.performClick(nil)
                try await Task.sleep(nanoseconds:900_000_000)
                try capture("progress-nl")
                while c.running{try await Task.sleep(nanoseconds:500_000_000)}
                try capture("end-nl")
                guard let r=c.state,c.problem==nil else{throw SetupIssue(c.problem ?? "failed")}
                c.flip();c.win.appearance=NSAppearance(named:.aqua);c.render();try capture("end-en")
                c.mainButton.performClick(nil)
                while c.running{try await Task.sleep(nanoseconds:300_000_000)}
                guard c.problem==nil,r.id==c.state?.id,ordinary(r.project.appendingPathComponent("outputs/two_phase_example/figures/two_phase_profiles.png")) else{throw SetupIssue("second-run")}
                print("Verified installer UI in NL/EN and recheck with the same profile.")
                fflush(stdout);NSApp.terminate(nil)
            }catch{print("UI failure",error);fflush(stdout);exit(5)}
        }
    }
}
#endif
