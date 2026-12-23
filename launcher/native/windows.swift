import CoreGraphics
import Foundation

// windows -> JSON list of the processes that have a real window on the screen. Tooltips and tray helpers are smaller.
let list =
    CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]]
    ?? []
let pids = Set(
    list.compactMap { w -> Int? in
        guard let b = w[kCGWindowBounds as String] as? [String: Double], (b["Width"] ?? 0) >= 240,
            (b["Height"] ?? 0) >= 160,
            (w[kCGWindowAlpha as String] as? Double ?? 1) > 0
        else { return nil }
        return w[kCGWindowOwnerPID as String] as? Int
    })
print(String(data: try! JSONSerialization.data(withJSONObject: pids.sorted()), encoding: .utf8)!)
