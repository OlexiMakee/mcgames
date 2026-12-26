import AVFoundation
import Carbon.HIToolbox
import Cocoa
import WebKit

/// The window, the menu bar, the shortcut, and what macOS lets only an app do: focus, monitors, the
/// microphone question.
final class App: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    var web: PageView!
    let server = Server(), overlay = Overlay(), remote = Remote()
    lazy var rules = PageRules { [server] in server.owns($0) }
    var theme: [String] = []
    var focused = 0, asked = "", lang = "en", placed = "", steady = 0, leaving = false
    func tr(_ uk: String, _ en: String) -> String { lang == "en" ? en : uk }
    /// Both menus and one column of cards side by side: see the widths in style.css.
    let smallest = NSSize(width: 900, height: 600)

    func applicationDidFinishLaunching(_ n: Notification) {
        let inside = Bundle.main.resourceURL!
        let code = inside.appendingPathComponent("launcher")
        let python = inside.appendingPathComponent("python/bin/python3")
        NSApp.activate(ignoringOtherApps: true)
        guard Place(python: python, code: code).ready() else { return NSApp.terminate(nil) }
        web = PageView(frame: .zero, configuration: WKWebViewConfiguration())
        web.navigationDelegate = rules
        web.uiDelegate = rules
        web.underPageBackgroundColor = .clear
        menu()
        window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 1180, height: 780),
            styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "McGames"
        window.titlebarAppearsTransparent = true
        paint("auto", "light-cool", "dark-cool")
        window.contentMinSize = smallest
        window.contentView = web
        window.makeFirstResponder(web)  // WebKit gives the controller only to the page that has the keyboard.
        window.isReleasedWhenClosed = false
        window.center()
        window.setFrameAutosaveName("main")
        // A size saved by an older version may be smaller than the limit.
        let now = window.contentLayoutRect.size
        if now.width < smallest.width || now.height < smallest.height {
            window.setContentSize(
                NSSize(width: max(now.width, smallest.width), height: max(now.height, smallest.height)))
        }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        // macOS counts a game's microphone request as ours. Ask here, not behind a full-screen game;
        // either answer is fine.
        if AVCaptureDevice.authorizationStatus(for: .audio) == .notDetermined {
            AVCaptureDevice.requestAccess(for: .audio) { _ in }
        }
        let started = server.start(
            python, in: code,
            ready: {
                Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in self.poll() }
                self.web.load(URLRequest(url: self.server.page))
            }, stopped: { self.failed("McGames stopped. Open it again.\nЛаунчер зупинився. Відкрий його ще раз.") })
        if !started { failed("McGames is damaged. Install it again.\nMcGames пошкоджений. Встанови його ще раз.") }
        hotkey()
    }

    /// The title bar shows the window's own color, so it takes the page color of the theme in style.css.
    func paint(_ name: String, _ light: String, _ dark: String) {
        guard [name, light, dark] != theme else { return }
        theme = [name, light, dark]
        func page(_ n: String) -> NSColor {
            let hex =
                [
                    "light": 0xf2f2f2, "light-warm": 0xf4ecdc, "light-cool": 0xf8fafc, "black": 0x000000,
                    "dark-warm": 0x1a1510, "dark-cool": 0x0b1120,
                ][n] ?? 0xf8fafc
            return NSColor(
                srgbRed: CGFloat(hex >> 16) / 255, green: CGFloat(hex >> 8 & 255) / 255, blue: CGFloat(hex & 255) / 255,
                alpha: 1)
        }
        window.appearance = name == "auto" ? nil : NSAppearance(named: name.hasPrefix("light") ? .aqua : .darkAqua)
        window.backgroundColor =
            name != "auto"
            ? page(name)
            : NSColor(name: nil) { $0.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua ? page(dark) : page(light) }
    }

    func failed(_ text: String) {
        let a = NSAlert()
        a.messageText = text
        a.runModal()
        NSApp.terminate(nil)
    }

    @objc func toggleHud() { server.post("hud", then: poll) }
    @objc func toggleSide() { web.evaluateJavaScript("document.dispatchEvent(new Event('toggle-side'))") }

    // Dark Souls ignores the controller until its window is active, and a game started from here opens behind us.
    // Only hands over focus we hold ourselves, so it never pulls the player out of another app.
    func focusGame(_ pid: Int?) {
        guard let pid else {
            focused = 0
            return
        }
        guard pid != focused, let game = NSRunningApplication(processIdentifier: pid_t(pid)) else { return }
        if game.isActive || !NSApp.isActive {
            focused = pid
            return
        }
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

    // A window dragged to another monitor becomes the choice for the next start. A few seconds of rest first:
    // games move their window about while they start.
    func follow(_ game: String?, _ at: NSScreen?) {
        guard let game, let at else {
            placed = ""
            steady = 0
            return
        }
        let now = game + " " + at.key
        steady = now == placed ? steady + 1 : 0
        placed = now
        if steady == 5 { server.post("moved", ["key": game, "display": at.key]) }
    }

    /// The settings page shows what macOS remembers; only this process can ask.
    func reportMic(_ known: String?) {
        let now =
            switch AVCaptureDevice.authorizationStatus(for: .audio) {
            case .authorized: "allowed"
            case .notDetermined: "ask"
            default: "denied"
            }
        if now != known { server.post("mic", ["status": now]) }
    }

    /// The Mac from the controller: Python knows the games, only this process may move the pointer.
    func updateRemote(_ j: [String: Any]) {
        guard let r = j["remote"] as? [String: Any], let on = r["on"] as? Bool else { return }
        let playing = !((j["running_games"] as? [String]) ?? []).isEmpty || j["starting"] is String
        remote.update(on: on, playing: playing, strangers: Set(r["strangers"] as? [Int] ?? []))
        if remote.status != r["status"] as? String { server.post("remote", ["status": remote.status]) }
    }

    /// The Python side has put everything into the Trash; what macOS keeps for the app goes here.
    func leave() {
        guard !leaving else { return }
        leaving = true
        let id = Bundle.main.bundleIdentifier!
        let library = FileManager.default.urls(for: .libraryDirectory, in: .userDomainMask)[0]
        for x in ["WebKit", "Caches", "HTTPStorages"] {
            try? FileManager.default.removeItem(at: library.appendingPathComponent(x + "/" + id))
        }
        UserDefaults.standard.removePersistentDomain(forName: id)
        failed(
            tr(
                "McGames видалено. Щоб звільнити місце, очисти Смітник.",
                "McGames is removed. Empty the Trash to free the space."))
    }

    /// Once a second. A reading that failed changes nothing: the next one follows.
    func poll() {
        server.live { j in
            if j["removed"] as? Bool == true { return self.leave() }
            let run = j["running"] as? [String: Any]
            let pid = run?["pid"] as? Int
            let at = pid.flatMap(screen(of:))
            self.overlay.show(j, on: at)
            self.follow(run?["key"] as? String, at)
            if let t = j["theme"] as? String, let l = j["theme_light"] as? String, let d = j["theme_dark"] as? String {
                self.paint(t, l, d)
            }
            self.reportMic(j["mic"] as? String)
            self.updateRemote(j)
            if let l = j["lang"] as? String, l != self.lang {
                self.lang = l
                self.menu()
            }
            self.askAfterGame((j["ask"] as? [String: Any])?["session"] as? String ?? "")
            self.focusGame(pid)
        }
    }

    // Carbon hot keys work over a full-screen game without the Accessibility permission.
    func hotkey() {
        var ref: EventHotKeyRef?
        var kind = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(
            GetApplicationEventTarget(),
            { _, _, me in
                Unmanaged<App>.fromOpaque(me!).takeUnretainedValue().toggleHud()
                return noErr
            }, 1, &kind, Unmanaged.passUnretained(self).toOpaque(), nil)
        RegisterEventHotKey(
            UInt32(kVK_ANSI_F), UInt32(controlKey | optionKey),
            EventHotKeyID(signature: 0x47444B, id: 1), GetApplicationEventTarget(), 0, &ref)
    }

    func menu() {
        let bar = NSMenu()
        func add(_ title: String, _ items: [NSMenuItem]) {
            let m = NSMenu(title: title)
            let i = NSMenuItem()
            items.forEach(m.addItem)
            i.submenu = m
            bar.addItem(i)
        }
        let hud = NSMenuItem(
            title: tr("Показати або сховати показники", "Show or Hide Numbers"), action: #selector(toggleHud),
            keyEquivalent: "f")
        hud.keyEquivalentModifierMask = [.control, .option]
        add(
            "McGames",
            [
                hud, .separator(),
                NSMenuItem(
                    title: tr("Закрити вікно", "Close Window"), action: #selector(NSWindow.performClose(_:)),
                    keyEquivalent: "w"),
                NSMenuItem(
                    title: tr("Вийти", "Quit"), action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q"),
            ])
        let side = NSMenuItem(
            title: tr("Показати або сховати бічне меню", "Show or Hide Side Menu"), action: #selector(toggleSide),
            keyEquivalent: "s")
        side.keyEquivalentModifierMask = [.control, .command]
        add(tr("Вигляд", "View"), [side])
        add(
            tr("Редагування", "Edit"),
            [
                NSMenuItem(title: tr("Вирізати", "Cut"), action: #selector(NSText.cut(_:)), keyEquivalent: "x"),
                NSMenuItem(title: tr("Копіювати", "Copy"), action: #selector(NSText.copy(_:)), keyEquivalent: "c"),
                NSMenuItem(title: tr("Вставити", "Paste"), action: #selector(NSText.paste(_:)), keyEquivalent: "v"),
                NSMenuItem(
                    title: tr("Вибрати все", "Select All"), action: #selector(NSText.selectAll(_:)), keyEquivalent: "a"),
            ])
        web?.names = [tr("Вирізати", "Cut"), tr("Копіювати", "Copy"), tr("Вставити", "Paste")]
        NSApp.mainMenu = bar
    }

    // Closing the window keeps recording the running game; Quit ends it.
    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { false }

    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows v: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }

    func applicationWillTerminate(_ n: Notification) {
        remote.end()
        server.stop()
    }
}
