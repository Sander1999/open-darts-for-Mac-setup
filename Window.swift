import AppKit

final class Panel:NSView {
    override var isFlipped:Bool {true}
    override func draw(_ dirtyRect:NSRect) {
        NSColor.windowBackgroundColor.setFill();bounds.fill()
        NSColor.separatorColor.setFill();NSRect(x:34,y:119,width:590,height:1).fill()
    }
}
final class SetupWindow:NSObject,NSApplicationDelegate,NSWindowDelegate {
    var win:NSWindow!
    var view:Panel!
    var dutch = Locale.preferredLanguages.first?.hasPrefix("nl") ?? false
    var running=false,started=false
    var problem:String?
    var state=Record.read()
    var progress:NSProgressIndicator!
    var status:NSTextField!
    var mainButton:NSButton!
    func t(_ nl:String,_ en:String)->String{dutch ? nl:en}
    func applicationDidFinishLaunching(_ notification:Notification) {
        let bar=NSMenu()
        let app=NSMenuItem()
        let sub=NSMenu()
        sub.addItem(withTitle:t("Stop open-DARTS Setup","Quit open-DARTS Setup"),action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        app.submenu=sub;bar.addItem(app);NSApp.mainMenu=bar
        win=NSWindow(contentRect:NSRect(x:0,y:0,width:658,height:451),styleMask:[.titled,.closable,.miniaturizable],backing:.buffered,defer:false)
        win.delegate=self;win.title="open-DARTS Setup";win.isReleasedWhenClosed=false
        win.center();render();win.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
        #if QA
        Inspect.start(self)
        #endif
    }
    func windowShouldClose(_ sender:NSWindow)->Bool{if running{NSSound.beep()};return !running}
    func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply {running ? .terminateCancel:.terminateNow}
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
    @discardableResult func label(_ value:String,_ x:Int,_ y:Int,_ w:Int,_ h:Int,_ size:CGFloat,_ weight:NSFont.Weight = .regular,_ color:NSColor = .labelColor)->NSTextField{
        let l=NSTextField(wrappingLabelWithString:value)
        l.frame=NSRect(x:x,y:y,width:w,height:h)
        l.textColor=color;l.font=NSFont.systemFont(ofSize:size,weight:weight)
        l.lineBreakMode = .byWordWrapping;l.maximumNumberOfLines=0;view.addSubview(l)
        return l
    }
    @discardableResult func button(_ value:String,_ x:Int,_ y:Int,_ w:Int,_ action:Selector,_ isDefault:Bool=false)->NSButton{
        let b=NSButton(title:value,target:self,action:action)
        b.controlSize = .large;b.bezelStyle = .rounded
        if isDefault{b.keyEquivalent="\r"}
        b.frame=NSRect(x:x,y:y,width:w,height:39)
        view.addSubview(b)
        return b
    }
    func detail(_ code:String)->String{
        switch code{
        case "integrity":return t("De bestanden komen niet overeen met de controlegetallen. Download het pakket opnieuw van de releasepagina.","Package verification failed. Get a fresh copy from the release page.")
        case "space":return t("Maak minimaal 3 GB schijfruimte vrij en probeer opnieuw.","Free at least 3 GB of disk space and try again.")
        case "python","packages","network":return t("Controleer je verbinding en probeer opnieuw. Geverifieerde downloads worden hergebruikt.","Check your connection and retry. Verified downloads will be reused.")
        case "locked":return t("Er is al een installatie bezig. Wacht tot die klaar is.","Another installation is running. Wait for it to finish.")
        case "occupied","folder":return t("De doelmap is bezet of niet privé beschrijfbaar. Controleer het logboek en je maprechten.","The destination is occupied or not privately writable. Check the log and folder permissions.")
        case "architecture":return t("Gebruik een Apple silicon Mac met macOS 14 of hoger.","Use an Apple silicon Mac with macOS 14 or later.")
        case "native","simulate","damaged","verify","dependencies":return t("De rekencontrole is mislukt. Bekijk het logboek. Opgeslagen projecten blijven staan.","The solver check failed. Review the log. Saved projects are preserved.")
        default:return t("De installatie is niet voltooid. Bekijk het logboek en probeer opnieuw.","Setup did not finish. Check the log and retry.")
        }
    }
    func phase(_ tag:String)->String{
        switch tag{
        case "python":return t("Python 3.11 ophalen","Downloading Python 3.11")
        case "extract":return t("Python voorbereiden","Preparing Python")
        case "packages":return t("Pakketten controleren","Checking packages")
        case "install":return t("Rekenomgeving installeren","Installing the environment")
        case "dependencies","verify":return t("Versies controleren","Checking versions")
        case "native":return t("ARM64-modules en rooster testen","Testing native modules and grid")
        case "simulate":return t("Eén dag simuleren in 100 cellen","Simulating one day in 100 cells")
        case "save":return t("Resultaten en voorbeelden bewaren","Saving results and examples")
        case "ready":return t("Gereed","Ready")
        default:return t("Installatie controleren","Checking setup")
        }
    }
    func render(){
        view=Panel(frame:NSRect(x:0,y:0,width:658,height:451))
        win.contentView=view
        let image=NSImageView(frame:NSRect(x:22,y:15,width:90,height:90))
        image.image=NSApp.applicationIconImage;image.imageScaling = .scaleProportionallyUpOrDown;view.addSubview(image)
        label("open-DARTS",119,27,321,42,30,.bold)
        label("2.1.0    ·    Apple silicon    ·    CPU / OpenMP",120,72,413,23,14,.medium,.secondaryLabelColor)
        let lang=button(dutch ? "English":"Nederlands",493,36,134,#selector(flip))
        lang.isEnabled = !running
        let ready=state?.kit==kitDigest && exists(pythonPath)
        let accent=NSColor.controlAccentColor
        if running {
            label(t("Even geduld","Setup in progress"),34,150,590,39,24,.bold)
            label(t("Je kunt andere apps blijven gebruiken. Sluit dit venster na de rekencontrole.","You can keep working in other apps. Leave this window open until the test finishes."),35,202,587,64,16)
            progress=NSProgressIndicator(frame:NSRect(x:36,y:274,width:584,height:18))
            progress.style = .bar;progress.isIndeterminate=false;progress.maxValue=100
            view.addSubview(progress)
            status=label(phase("check"),36,308,586,53,14,.medium,.secondaryLabelColor)
            button(t("Toon logboek","Show log"),29,388,154,#selector(log))
        }else if let why=problem {
            label(t("Controle nodig","Action required"),34,145,590,42,25,.bold)
            label(detail(why),35,199,585,87,16)
            label("open-DARTS 2.1.0    ·    "+why,35,297,585,50,14,.medium,.secondaryLabelColor)
            button(t("Toon logboek","Show log"),29,388,154,#selector(log))
            mainButton=button(ready ? t("Herstel installatie","Repair installation"):t("Probeer opnieuw","Retry"),392,387,238,#selector(start),true)
        }else if ready, let record=state{
            label(started ? t("Rekenproef geslaagd","Simulation passed"):t("Geïnstalleerd","Installed"),34,142,575,40,25,.bold)
            label(t("Je project staat in ~/Open-DARTS/\(record.workspace). Open de voorbeelden en bekijk het drukprofiel van de eerste dag.","Your project is in ~/Open-DARTS/\(record.workspace). Open the examples to see the day-one pressure profile."),35,196,577,62,15)
            label(t("Python-interpreter voor je editor","Python interpreter for your editor"),35,267,575,26,14,.semibold,accent)
            let path=label("~/.local/share/python-envs/open-darts-2.1.0-arm64/current/python/bin/python3.11",35,296,575,46,13,.regular,.secondaryLabelColor)
            path.isSelectable=true
            button(t("Kopieer Python-pad","Copy Python path"),30,341,190,#selector(copyPython))
            button(t("Toon figuur","Show plot"),223,341,143,#selector(plot))
            mainButton=button(t("Opnieuw testen","Run checks again"),30,390,185,#selector(start))
            button(t("Open voorbeelden","Open examples"),391,389,239,#selector(open),true)
        }else{
            label(t("Aan de slag op je Mac","Get started on your Mac"),34,141,590,40,25,.bold)
            label(t("Installeer open-DARTS en Python 3.11 voor je eigen account. Je krijgt een tweefasenmodel en een geothermisch voorbeeld.","Install open-DARTS and Python 3.11 for your account. Get a two-phase model and a geothermal example."),35,193,585,71,16)
            label(t("243 MB van Astral en PyPI    ·    3 GB vrije ruimte","243 MB from Astral and PyPI    ·    3 GB free space"),35,272,583,28,14,.semibold,accent)
            label(t("Na installatie rekent de app één dag door. Je bestaande Python-omgevingen en projecten blijven intact.","Setup runs a one-day simulation. Your existing Python environments and projects stay intact."),35,308,580,59,14,.regular,.secondaryLabelColor)
            button(t("Meer informatie","Details"),28,388,176,#selector(more))
            mainButton=button(t("Installeer en test","Install and test"),393,388,237,#selector(start),true)
        }
    }
    @objc func flip(){if !running{dutch.toggle();render()}}
    @objc func more(){NSWorkspace.shared.open(resources.appendingPathComponent("About.txt"))}
    @objc func log(){if exists(logPath){NSWorkspace.shared.activateFileViewerSelecting([logPath])}else{NSWorkspace.shared.selectFile(nil,inFileViewerRootedAtPath:root.path)}}
    @objc func open(){if let u=state?.project,exists(u){NSWorkspace.shared.open(u)}else{NSWorkspace.shared.open(examples)}}
    @objc func plot(){
        guard let record=state else{return}
        let image=record.folder.appendingPathComponent("test/figures/two_phase_profiles.png")
        if ordinary(image){NSWorkspace.shared.open(image)}else{open()}
    }
    @objc func copyPython(){NSPasteboard.general.clearContents();NSPasteboard.general.setString(pythonPath.path,forType:.string)}
    @objc func start(){
        guard !running else{return}
        let repair=problem != nil && state != nil && problem != "locked"
        running=true;problem=nil;render()
        DispatchQueue.global(qos:.userInitiated).async{[weak self] in
            let engine=Setup{n,key,value in
                DispatchQueue.main.async{[weak self] in
                    guard let self,self.running else{return}
                    self.progress.doubleValue=Double(n)
                    self.status.stringValue="\(n)%    "+self.phase(key)+(value.isEmpty ? "":"    ·    "+value)
                }
            }
            do{
                let result=try engine.run(repair:repair)
                DispatchQueue.main.async{[weak self] in self?.finish(result,nil)}
            }catch{
                let why=(error as? SetupIssue)?.description ?? engine.stage
                DispatchQueue.main.async{[weak self] in self?.finish(nil,why)}
            }
        }
    }
    func finish(_ item:Record?,_ code:String?) {
        running=false;started=true;problem=code;state=item ?? Record.read()
        render()
    }
}
