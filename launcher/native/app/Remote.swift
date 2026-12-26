import Cocoa
import GameController
import IOKit.hid

/// The Mac from a PlayStation controller: its touchpad is a touchpad, Cross is the space bar, its arrows are arrows. Never while a game runs or
/// is in front, so a game keeps the controller to itself. The page inside the app listens to the same controller and would
/// take away our handlers, so the values are read by a timer instead.
final class Remote {
    /// Shown in the bottom bar: off, works, game, denied (macOS has not allowed it yet), none (no such controller).
    private(set) var status = "off"
    private var timer: Timer?
    private var wanted: Bool?
    private var strangers: Set<Int> = []
    private var touch = Touch(), button = false, right = false
    private var at = CGPoint.zero, rest = CGPoint.zero
    private var began = 0.0, path = 0.0, fingers = 0, last = 0.0

    /// Streams of a game from another machine, and Java, which Minecraft runs in.
    private static let games = [
        "com.nvidia.gfnpc", "com.moonlight-stream.Moonlight", "com.playstation.RemotePlay", "re.chiaki.Chiaki",
        "net.java.openjdk.java", "com.valvesoftware.SteamLink",
    ]
    /// Shops call themselves games too, but there is something to click in them.
    private static let shops = ["com.valvesoftware.steam", "com.epicgames.EpicGamesLauncher", "com.gog.galaxy"]

    /// Once a second. `playing`: a game of the library runs or starts; `strangers`: Windows programs that are no shop.
    func update(on: Bool, playing: Bool, strangers: Set<Int>) {
        let turnedOn = wanted == false && on
        wanted = on
        self.strangers = strangers
        status = now(on, playing, strangers)
        if turnedOn && !AXIsProcessTrusted() {
            AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue(): true] as CFDictionary)
        }
        status == "works" ? begin() : end()
    }

    private func now(_ on: Bool, _ playing: Bool, _ strangers: Set<Int>) -> String {
        if !on { return "off" }
        if !AXIsProcessTrusted() { return "denied" }
        if playing || Remote.isGame(NSWorkspace.shared.frontmostApplication, strangers) { return "game" }
        return pad == nil ? "none" : "works"
    }

    static func isGame(_ app: NSRunningApplication?, _ strangers: Set<Int>) -> Bool {
        guard let app, app != .current else { return false }
        if strangers.contains(Int(app.processIdentifier)) { return true }
        let id = app.bundleIdentifier ?? ""
        if shops.contains(id) { return false }
        if games.contains(id) || app.executableURL?.path.contains("/steamapps/common/") == true { return true }
        let info = app.bundleURL.flatMap(Bundle.init)?.infoDictionary
        return (info?["LSApplicationCategoryType"] as? String)?.contains("games") == true
    }

    private var pad: GCController? {
        GCController.controllers().first { $0.physicalInputProfile.dpads[GCInputDualShockTouchpadOne] != nil }
    }

    private func begin() {
        guard timer == nil else { return }
        GCController.shouldMonitorBackgroundEvents = true
        // What is held now was pressed for something else.
        (touch, button, before) = (Touch(), true, Set(Remote.keys.keys))
        woken = 0
        let t = Timer(timeInterval: 1 / 120, repeats: true) { [weak self] _ in self?.look() }
        RunLoop.main.add(t, forMode: .common)
        timer = t
    }

    func end() {
        guard let t = timer else { return }
        t.invalidate()
        timer = nil
        if held { click(false) }
        for name in typed.keys { key(name, false) }
    }

    // ---- one reading

    private struct Touch { var one: CGPoint?, two: CGPoint? }
    private var held = false

    private func look() {
        guard let p = pad?.physicalInputProfile else { return end() }
        // Asked at every reading, not once a second: the first press in a game must not reach it.
        if front != NSWorkspace.shared.frontmostApplication?.processIdentifier { return changed() }
        func finger(_ name: String) -> CGPoint? {
            guard let d = p.dpads[name], d.xAxis.value != 0 || d.yAxis.value != 0 else { return nil }
            // The pad is 1920 by 1080 points, both given as -1...1; macOS counts down.
            return CGPoint(x: CGFloat(d.xAxis.value), y: -CGFloat(d.yAxis.value) * 0.5625)
        }
        func corner(_ name: String) -> Bool { p.dpads[name]?.xAxis.value == -1 && p.dpads[name]?.yAxis.value == 1 }
        let time = ProcessInfo.processInfo.systemUptime
        let short = corner(GCInputDualShockTouchpadOne) && corner(GCInputDualShockTouchpadTwo)
        if short { wake(time) }
        let new =
            short ? Touch() : Touch(one: finger(GCInputDualShockTouchpadOne), two: finger(GCInputDualShockTouchpadTwo))
        move(new, time)
        touch = new
        last = time

        let down = p.buttons[GCInputDualShockTouchpadButton]?.isPressed ?? false
        if down != button {
            button = down
            if down { right = new.one != nil && new.two != nil }
            if down || held { click(down) }
            path = 1  // Pressed, so this touch is no tap.
        }
        press(p, time)
    }

    // ---- keys

    /// Key codes of Space and the arrows.
    private static let keys: [String: CGKeyCode] = ["cross": 49, "left": 123, "right": 124, "down": 125, "up": 126]
    private var before = Set<String>(), typed: [String: Double] = [:]  // Held keys and when each repeats

    private func press(_ p: GCPhysicalInputProfile, _ time: Double) {
        let d = p.dpads[GCInputDirectionPad]
        let now = Set(
            [
                "cross": p.buttons[GCInputButtonA], "left": d?.left, "right": d?.right, "down": d?.down, "up": d?.up,
            ].filter { $0.value?.isPressed == true }.keys)
        for name in typed.keys where !now.contains(name) { key(name, false) }
        // In our own window the page itself walks and presses: see pad.js.
        if !NSApp.isActive {
            for name in now.subtracting(before) {
                key(name, true)
                typed[name] = time + NSEvent.keyRepeatDelay
            }
        }
        // A held arrow repeats, as on a keyboard; a held Space would pause and go on by turns.
        for (name, at) in typed where name != "cross" && time >= at {
            key(name, true, again: true)
            typed[name] = time + NSEvent.keyRepeatInterval
        }
        before = now
    }

    private func key(_ name: String, _ down: Bool, again: Bool = false) {
        if !down { typed[name] = nil }
        let e = CGEvent(keyboardEventSource: nil, virtualKey: Remote.keys[name]!, keyDown: down)
        if name != "cross" { e?.flags = [.maskNumericPad, .maskSecondaryFn] }
        if again { e?.setIntegerValueField(.keyboardEventAutorepeat, value: 1) }
        e?.post(tap: .cghidEventTap)
    }

    // ---- the full report

    private var woken = 0.0

    /// Over Bluetooth a DualSense sends a short report without the touchpad until someone reads its calibration; then
    /// both fingers seem to rest in the upper left corner. A game or Steam does it too, but nobody has to run.
    private func wake(_ time: Double) {
        guard time - woken > 3 else { return }
        woken = time
        DispatchQueue.global().async {
            let all = IOHIDManagerCreate(kCFAllocatorDefault, 0)
            IOHIDManagerSetDeviceMatching(
                all, ["VendorID": 0x54C, "DeviceUsagePage": 1, "DeviceUsage": 5] as CFDictionary)
            IOHIDManagerOpen(all, 0)
            for d in IOHIDManagerCopyDevices(all) as? Set<IOHIDDevice> ?? [] {
                var data = [UInt8](repeating: 0, count: 64)
                var size = 64
                // 5 on a DualSense, 2 on a DualShock 4.
                for id in [5, 2] where IOHIDDeviceGetReport(d, kIOHIDReportTypeFeature, id, &data, &size) == 0 { break }
            }
            IOHIDManagerClose(all, 0)
        }
    }

    private var front: pid_t? = nil
    private func changed() {
        front = NSWorkspace.shared.frontmostApplication?.processIdentifier
        if Remote.isGame(NSWorkspace.shared.frontmostApplication, strangers) {
            status = "game"
            end()
        }
    }

    private func move(_ new: Touch, _ time: Double) {
        let count = (new.one == nil ? 0 : 1) + (new.two == nil ? 0 : 1)
        if count > 0 && touch.one == nil && touch.two == nil {
            (began, path, fingers) = (time, 0, 0)
            at = CGEvent(source: nil)?.location ?? at
            rest = .zero
        }
        fingers = max(fingers, count)
        func way(_ a: CGPoint?, _ b: CGPoint?) -> CGPoint? {
            guard let a, let b else { return nil }
            let d = CGPoint(x: b.x - a.x, y: b.y - a.y)
            return hypot(d.x, d.y) < 0.4 ? d : nil  // Farther is another finger, not a movement.
        }
        let one = way(touch.one, new.one)
        let two = way(touch.two, new.two)
        if let d = one ?? two, d != .zero {
            let length = hypot(d.x, d.y)
            path += length
            // A slow finger is exact, a fast one crosses the screen.
            let speed = length / max(time - last, 1 / 240)
            if count == 2 && !held {
                scroll(d.y * 700, d.x * 700)
            } else if count == 1 || held {
                point(d, 380 + 900 * min(1, speed / 5))
            }
        }
        if count == 0 && fingers > 0 {
            if Remote.tapToClick && time - began < 0.2 && path < 0.04 {
                right = fingers == 2
                click(true)
                click(false)
            }
            fingers = 0
        }
    }

    // ---- what the Mac gets

    private func point(_ d: CGPoint, _ gain: CGFloat) {
        let to = CGPoint(x: at.x + d.x * gain, y: at.y + d.y * gain)
        at = Remote.onScreen(to, from: at)
        let kind: CGEventType = !held ? .mouseMoved : right ? .rightMouseDragged : .leftMouseDragged
        let e = CGEvent(
            mouseEventSource: nil, mouseType: kind, mouseCursorPosition: at, mouseButton: right ? .right : .left)
        e?.setIntegerValueField(.mouseEventDeltaX, value: Int64((d.x * gain).rounded()))
        e?.setIntegerValueField(.mouseEventDeltaY, value: Int64((d.y * gain).rounded()))
        e?.post(tap: .cghidEventTap)
    }

    /// The pointer passes from one monitor to the next and stops at the outer edges.
    static func onScreen(_ to: CGPoint, from: CGPoint) -> CGPoint {
        var ids = [CGDirectDisplayID](repeating: 0, count: 16)
        var n: UInt32 = 0
        CGGetActiveDisplayList(16, &ids, &n)
        let all = ids.prefix(Int(n)).map(CGDisplayBounds)
        if all.contains(where: { $0.contains(to) }) { return to }
        guard let b = all.first(where: { $0.contains(from) }) ?? all.first else { return to }
        return CGPoint(x: min(max(to.x, b.minX), b.maxX - 1), y: min(max(to.y, b.minY), b.maxY - 1))
    }

    private var clicks = 0, clicked = 0.0, clickedAt = CGPoint.zero

    private func click(_ down: Bool) {
        if touch.one == nil && touch.two == nil && fingers == 0 { at = CGEvent(source: nil)?.location ?? at }
        let time = ProcessInfo.processInfo.systemUptime
        if down {
            let near = hypot(at.x - clickedAt.x, at.y - clickedAt.y) < 6
            clicks = near && time - clicked < NSEvent.doubleClickInterval ? clicks + 1 : 1
            (clicked, clickedAt) = (time, at)
        }
        held = down
        let kind: CGEventType =
            right ? (down ? .rightMouseDown : .rightMouseUp) : (down ? .leftMouseDown : .leftMouseUp)
        let e = CGEvent(
            mouseEventSource: nil, mouseType: kind, mouseCursorPosition: at, mouseButton: right ? .right : .left)
        e?.setIntegerValueField(.mouseEventClickState, value: Int64(clicks))
        e?.post(tap: .cghidEventTap)
    }

    private func scroll(_ y: CGFloat, _ x: CGFloat) {
        let sign: CGFloat = Remote.natural ? 1 : -1
        rest = CGPoint(x: rest.x + x * sign, y: rest.y + y * sign)
        let whole = CGPoint(x: rest.x.rounded(.towardZero), y: rest.y.rounded(.towardZero))
        guard whole != .zero else { return }
        rest = CGPoint(x: rest.x - whole.x, y: rest.y - whole.y)
        CGEvent(
            scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 2, wheel1: Int32(whole.y), wheel2: Int32(whole.x),
            wheel3: 0)?.post(tap: .cghidEventTap)
    }

    // The person's own settings of the Mac's touchpad.
    private static var natural: Bool {
        UserDefaults.standard.object(forKey: "com.apple.swipescrolldirection") as? Bool ?? true
    }
    private static var tapToClick: Bool {
        ["com.apple.AppleMultitouchTrackpad", "com.apple.driver.AppleBluetoothMultitouch.trackpad"].contains {
            CFPreferencesCopyAppValue("Clicking" as CFString, $0 as CFString) as? Bool == true
        }
    }
}
