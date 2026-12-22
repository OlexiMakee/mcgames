import Cocoa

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
