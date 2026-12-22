import AVFoundation
import Carbon.HIToolbox
import Cocoa
import WebKit

/// The monitor that shows most of the program's biggest window.
func screen(of pid: Int) -> NSScreen? {
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
    let frames = list.filter { $0[kCGWindowOwnerPID as String] as? Int == pid }
        .compactMap { ($0[kCGWindowBounds as String] as? NSDictionary).flatMap { CGRect(dictionaryRepresentation: $0) } }
    guard let f = frames.max(by: { $0.width * $0.height < $1.width * $1.height }), f.width > 300, f.height > 200 else { return nil }
    func shared(_ s: NSScreen) -> CGFloat { let r = CGDisplayBounds(s.number).intersection(f); return r.isNull ? 0 : r.width * r.height }
    return NSScreen.screens.max { shared($0) < shared($1) }
}

extension NSScreen {
    var number: CGDirectDisplayID { deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? CGDirectDisplayID ?? 0 }
    /// The same id as in displays.swift.
    var key: String { "\(CGDisplayVendorNumber(number))-\(CGDisplayModelNumber(number))-\(CGDisplaySerialNumber(number))" }
}

/// Numbers over the game: click-through, never takes focus, follows into full-screen spaces.
/// One black shape around the MacBook's notch, whichever monitor the game is on: speed and load on its left, memory on its
/// right, both sides equally wide. Without a notch (lid closed) one line at the top centre of the game's monitor.
final class Overlay {
    let labels = [NSTextField(labelWithString: ""), NSTextField(labelWithString: "")]
    let box = NSView()
    let pad: CGFloat = 20
    lazy var panel: NSPanel = {
        let p = NSPanel(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        // Wine raises an active full-screen game above the shielding level; only the maximum clears it.
        p.level = NSWindow.Level(Int(CGWindowLevelForKey(.maximumWindow)))
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary, .ignoresCycle]
        p.ignoresMouseEvents = true
        p.hidesOnDeactivate = false
        p.isOpaque = false
        p.backgroundColor = .clear
        p.hasShadow = false
        box.wantsLayer = true
        box.layer?.cornerRadius = 12
        box.layer?.maskedCorners = [.layerMinXMinYCorner, .layerMaxXMinYCorner]
        box.layer?.backgroundColor = NSColor.black.cgColor
        for l in labels { l.maximumNumberOfLines = 1; box.addSubview(l) }
        p.contentView = box
        return p
    }()

    func line(_ j: [String: Any], _ live: [String: Any], _ size: CGFloat, _ names: [String]) -> NSAttributedString {
        let on = Set(j["overlay_items"] as? [String] ?? []), en = j["lang"] as? String == "en", unit = en ? "GB" : "ГБ"
        func value(_ k: String) -> Int? { on.contains(k) ? (live[k] as? NSNumber).map { Int($0.doubleValue.rounded()) } : nil }
        func gb(_ k: String) -> String? {
            (live[k] as? Int).map { String(format: "%.1f", Double($0) / 1024).replacingOccurrences(of: ".", with: en ? "." : ",") }
        }
        let parts: [(String, [String?])] = [
            ("FPS", [on.contains("fps") ? value("fps").map(String.init) ?? "?" : nil]),
            ("GPU", [value("gpu").map { "\($0)%" }, value("gpu_c").map { "\($0)°" }]),
            ("CPU", [value("cpu").map { "\($0)%" }, value("cpu_c").map { "\($0)°" }]),
            ("RAM", [on.contains("ram") ? gb("ram_mb").map { "\($0)/\(j["ram_gb"] ?? "?") \(unit)" } : nil]),
            ("VRAM", [on.contains("vram") ? gb("vram_mb").map { "\($0) \(unit)" } : nil]),
            ("SWAP", [on.contains("swap") ? gb("swap_mb").map { "\($0) \(unit)" } : nil])]
        let out = NSMutableAttributedString()
        for (name, values) in parts where names.contains(name) {
            let v = values.compactMap { $0 }.joined(separator: " ")
            if v.isEmpty { continue }
            if out.length > 0 { out.append(NSAttributedString(string: "    ", attributes: [.font: NSFont.systemFont(ofSize: size)])) }
            out.append(NSAttributedString(string: name + " ", attributes: [.font: NSFont.systemFont(ofSize: size - 2, weight: .bold),
                                                                          .foregroundColor: NSColor(srgbRed: 0.96, green: 0.72, blue: 0.24, alpha: 1)]))
            out.append(NSAttributedString(string: v, attributes: [.font: NSFont.monospacedDigitSystemFont(ofSize: size, weight: .semibold),
                                                                  .foregroundColor: NSColor.white]))
            // The arrow keeps its place while swap stands still, so the black shape does not jump.
            if name == "SWAP" {
                out.append(NSAttributedString(string: " ↑", attributes: [.font: NSFont.systemFont(ofSize: size, weight: .bold),
                                                                         .foregroundColor: live["swap_up"] as? Bool == true ? NSColor.systemRed : .clear]))
            }
        }
        return out
    }

    func show(_ j: [String: Any], on screen: NSScreen?) {
        guard j["overlay"] as? Bool == true, let run = j["running"] as? [String: Any],
              let live = run["live"] as? [String: Any], !live.isEmpty, let screen = NSScreen.screens.first(where: { ($0.auxiliaryTopLeftArea?.width ?? 0) > 0 }) ?? screen ?? NSScreen.screens.first
        else { return panel.orderOut(nil) }
        _ = panel
        var left = NSRect.zero, right = NSRect.zero
        if let l = screen.auxiliaryTopLeftArea, let r = screen.auxiliaryTopRightArea, l.width > 0 { (left, right) = (l, r) }
        let notch = left.width > 0, groups = notch ? [["FPS", "GPU", "CPU"], ["RAM", "VRAM", "SWAP"]] : [["FPS", "GPU", "CPU", "RAM", "VRAM", "SWAP"], []]
        let room = (notch ? left.width : screen.frame.width) - 2 * pad, high = notch ? left.height : 32
        var size: CGFloat = 14, sizes: [NSSize] = []
        repeat {
            for (l, g) in zip(labels, groups) { l.attributedStringValue = line(j, live, size, g) }
            sizes = labels.map { $0.attributedStringValue.length > 0 ? $0.fittingSize : .zero }
            size -= 1
        } while sizes.contains { $0.width > room } && size > 8
        let widest = sizes.map(\.width).max()!.rounded(.up)
        guard widest > 0 else { return panel.orderOut(nil) }
        // A side with every number switched off shrinks to nothing behind the notch.
        let side = sizes.map { $0.width > 0 ? widest + 2 * pad : 0 }
        let from = notch ? left.maxX - side[0] : screen.frame.midX - side[0] / 2, to = notch ? right.minX + side[1] : from + side[0]
        for (i, start) in [0, to - from - side[1]].enumerated() {
            labels[i].frame = NSRect(x: start + (side[i] - sizes[i].width) / 2, y: (high - sizes[i].height) / 2, width: sizes[i].width, height: sizes[i].height)
        }
        panel.setFrame(NSRect(x: from, y: screen.frame.maxY - high, width: to - from, height: high), display: true)
        panel.orderFrontRegardless()
    }
}

final class App: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    var window: NSWindow!
    var web: WKWebView!
    var server: Process?
    let toServer = Pipe()
    var base = "", token = ""
    let overlay = Overlay()
    var theme: [String] = []
    var focused = 0, asked = "", lang = "en", placed = "", steady = 0
    func tr(_ uk: String, _ en: String) -> String { lang == "en" ? en : uk }

    func applicationDidFinishLaunching(_ n: Notification) {
        menu()
        web = WKWebView(frame: .zero, configuration: WKWebViewConfiguration())
        web.navigationDelegate = self
        web.uiDelegate = self
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1180, height: 780),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "Mc'Games"
        window.titlebarAppearsTransparent = true
        paint("auto", "light-cool", "dark-cool")
        window.minSize = NSSize(width: 760, height: 520)
        window.contentView = web
        window.isReleasedWhenClosed = false
        window.center()
        window.setFrameAutosaveName("main")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        // macOS counts a game's microphone request as ours. Ask here, not behind a full-screen game; either answer is fine.
        if AVCaptureDevice.authorizationStatus(for: .audio) == .notDetermined {
            AVCaptureDevice.requestAccess(for: .audio) { _ in }
        }
        start()
        hotkey()
    }

    /// The title bar shows the window's own color, so it takes the page color of the theme in style.css.
    func paint(_ name: String, _ light: String, _ dark: String) {
        guard [name, light, dark] != theme else { return }
        theme = [name, light, dark]
        func page(_ n: String) -> NSColor {
            let hex = ["light": 0xf2f2f2, "light-warm": 0xf4ecdc, "light-cool": 0xf8fafc, "black": 0x000000, "dark-warm": 0x1a1510, "dark-cool": 0x0b1120][n] ?? 0xf8fafc
            return NSColor(srgbRed: CGFloat(hex >> 16) / 255, green: CGFloat(hex >> 8 & 255) / 255, blue: CGFloat(hex & 255) / 255, alpha: 1)
        }
        window.appearance = name == "auto" ? nil : NSAppearance(named: name.hasPrefix("light") ? .aqua : .darkAqua)
        window.backgroundColor = name != "auto" ? page(name) : NSColor(name: nil) { $0.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua ? page(dark) : page(light) }
    }

    func start() {
        let dir = Bundle.main.bundleURL.deletingLastPathComponent().appendingPathComponent("launcher")
        let p = Process(), out = Pipe()
        p.executableURL = dir.appendingPathComponent(".venv/bin/python")
        p.arguments = ["-m", "gamedeck", "serve"]
        p.currentDirectoryURL = dir
        p.standardOutput = out
        p.standardInput = toServer
        out.fileHandleForReading.readabilityHandler = { h in
            guard let j = try? JSONSerialization.jsonObject(with: h.availableData) as? [String: Any],
                  let port = j["port"] as? Int, let token = j["token"] as? String else { return }
            h.readabilityHandler = nil
            DispatchQueue.main.async {
                self.base = "http://127.0.0.1:\(port)"
                self.token = token
                Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in self.poll() }
                self.web.load(URLRequest(url: URL(string: "\(self.base)/#\(token)")!))
            }
        }
        p.terminationHandler = { _ in DispatchQueue.main.async { self.failed("Mc'Games stopped. Open it again.\nЛаунчер зупинився. Відкрий його ще раз.") } }
        do { try p.run(); server = p } catch {
            failed("The launcher folder must be next to Mc'Games.app.\nПапка launcher має лежати поруч із Mc'Games.app.")
        }
    }

    func failed(_ text: String) {
        let a = NSAlert()
        a.messageText = text
        a.runModal()
        NSApp.terminate(nil)
    }

    @objc func toggleHud() { post("hud") }

    // Dark Souls ignores the controller until its window is active, and a game started from here opens behind us.
    // Only hands over focus we hold ourselves, so it never pulls the player out of another app.
    func focusGame(_ pid: Int?) {
        guard let pid else { focused = 0; return }
        guard pid != focused, let game = NSRunningApplication(processIdentifier: pid_t(pid)) else { return }
        if game.isActive || !NSApp.isActive { focused = pid; return }
        NSApp.yieldActivation(to: game)
        game.activate(from: .current, options: [.activateAllWindows])
    }

    // The game has just closed, so the question may come forward; once per session.
    func askAfterGame(_ session: String) {
        if !session.isEmpty && session != asked {
            window.makeKeyAndOrderFront(nil)
            NSApp.activate(ignoringOtherApps: true)
        }
        asked = session
    }

    func post(_ path: String, _ body: [String: Any] = [:]) {
        var r = URLRequest(url: URL(string: base + "/api/" + path)!)
        r.httpMethod = "POST"
        r.setValue(token, forHTTPHeaderField: "X-Token")
        r.httpBody = try? JSONSerialization.data(withJSONObject: body)
        URLSession.shared.dataTask(with: r) { _, _, _ in self.poll() }.resume()
    }

    // A window dragged to another monitor becomes the choice for the next start. A few seconds of rest first:
    // games move their window about while they start.
    func follow(_ game: String?, _ at: NSScreen?) {
        guard let game, let at else { placed = ""; steady = 0; return }
        let now = game + " " + at.key
        steady = now == placed ? steady + 1 : 0
        placed = now
        if steady == 5 { post("moved", ["key": game, "display": at.key]) }
    }

    /// The settings page shows what macOS remembers; only this process can ask.
    func reportMic(_ known: String?) {
        let now = switch AVCaptureDevice.authorizationStatus(for: .audio) { case .authorized: "allowed"; case .notDetermined: "ask"; default: "denied" }
        if now != known { post("mic", ["status": now]) }
    }

    func poll() {
        var r = URLRequest(url: URL(string: base + "/api/live")!)
        r.setValue(token, forHTTPHeaderField: "X-Token")
        URLSession.shared.dataTask(with: r) { d, _, _ in
            let j = d.flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [String: Any]
            DispatchQueue.main.async {
                let run = j?["running"] as? [String: Any], at = (run?["pid"] as? Int).flatMap(screen(of:))
                self.overlay.show(j ?? [:], on: at)
                self.follow(run?["key"] as? String, at)
                if let t = j?["theme"] as? String, let l = j?["theme_light"] as? String, let d = j?["theme_dark"] as? String { self.paint(t, l, d) }
                self.reportMic(j?["mic"] as? String)
                if let l = j?["lang"] as? String, l != self.lang { self.lang = l; self.menu() }
                self.askAfterGame((j?["ask"] as? [String: Any])?["session"] as? String ?? "")
                self.focusGame((j?["running"] as? [String: Any])?["pid"] as? Int)
            }
        }.resume()
    }

    // Carbon hot keys work over a full-screen game without the Accessibility permission.
    func hotkey() {
        var ref: EventHotKeyRef?
        var kind = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, _, me in
            Unmanaged<App>.fromOpaque(me!).takeUnretainedValue().toggleHud()
            return noErr
        }, 1, &kind, Unmanaged.passUnretained(self).toOpaque(), nil)
        RegisterEventHotKey(UInt32(kVK_ANSI_F), UInt32(controlKey | optionKey),
                            EventHotKeyID(signature: 0x47444B, id: 1), GetApplicationEventTarget(), 0, &ref)
    }

    func menu() {
        let bar = NSMenu()
        func add(_ title: String, _ items: [NSMenuItem]) {
            let m = NSMenu(title: title), i = NSMenuItem()
            items.forEach(m.addItem)
            i.submenu = m
            bar.addItem(i)
        }
        let hud = NSMenuItem(title: tr("Показати або сховати показники", "Show or Hide Numbers"), action: #selector(toggleHud), keyEquivalent: "f")
        hud.keyEquivalentModifierMask = [.control, .option]
        add("Mc'Games", [hud, .separator(),
                     NSMenuItem(title: tr("Закрити вікно", "Close Window"), action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w"),
                     NSMenuItem(title: tr("Вийти", "Quit"), action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")])
        add(tr("Редагування", "Edit"), [NSMenuItem(title: tr("Вирізати", "Cut"), action: #selector(NSText.cut(_:)), keyEquivalent: "x"),
                            NSMenuItem(title: tr("Копіювати", "Copy"), action: #selector(NSText.copy(_:)), keyEquivalent: "c"),
                            NSMenuItem(title: tr("Вставити", "Paste"), action: #selector(NSText.paste(_:)), keyEquivalent: "v"),
                            NSMenuItem(title: tr("Вибрати все", "Select All"), action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")])
        NSApp.mainMenu = bar
    }

    // Closing the window keeps recording the running game; Quit ends it.
    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { false }

    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows v: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }

    func applicationWillTerminate(_ n: Notification) {
        server?.terminationHandler = nil
        try? toServer.fileHandleForWriting.close()
    }

    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = a.request.url, a.targetFrame?.isMainFrame ?? true, !u.absoluteString.hasPrefix(base) else {
            return decisionHandler(.allow)
        }
        if u.scheme == "https" { NSWorkspace.shared.open(u) }
        decisionHandler(.cancel)
    }

    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction,
                 windowFeatures f: WKWindowFeatures) -> WKWebView? {
        if let u = a.request.url, u.scheme == "https" { NSWorkspace.shared.open(u) }
        return nil
    }
}

let app = NSApplication.shared
let delegate = App()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
