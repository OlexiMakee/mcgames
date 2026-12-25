import CoreGraphics
import Foundation

// windows -> {"pids": processes with a real window on the screen, "front": the one whose window is on top, or 0,
// "questions": {window: process} of windows as small as a question, on any desktop}.
// Tooltips and tray helpers are smaller.
let list =
    CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]]
    ?? []
// macOS lists them from the front to the back.
let real = list.filter { w in
    guard let b = w[kCGWindowBounds as String] as? [String: Double] else { return false }
    return (b["Width"] ?? 0) >= 240 && (b["Height"] ?? 0) >= 160 && (w[kCGWindowAlpha as String] as? Double ?? 1) > 0
}
let owner = { (w: [String: Any]) in w[kCGWindowOwnerPID as String] as? Int ?? 0 }
// Layer 0 holds the programs' own windows; the menu bar, the Dock and the numbers over a game lie above it.
let front = real.first { $0[kCGWindowLayer as String] as? Int == 0 }.map(owner) ?? 0
let every =
    CGWindowListCopyWindowInfo([.optionAll, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
var questions: [String: Int] = [:]
for w in every where w[kCGWindowLayer as String] as? Int == 0 {
    guard let b = w[kCGWindowBounds as String] as? [String: Double], let id = w[kCGWindowNumber as String] as? Int,
        300...900 ~= (b["Width"] ?? 0), 120...450 ~= (b["Height"] ?? 0)
    else { continue }
    questions[String(id)] = owner(w)
}
let out: [String: Any] = ["pids": Set(real.map(owner)).sorted(), "front": front, "questions": questions]
print(String(data: try! JSONSerialization.data(withJSONObject: out), encoding: .utf8)!)
