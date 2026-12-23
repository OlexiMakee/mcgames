import Cocoa

/// The monitor that shows most of the program's biggest window.
func screen(of pid: Int) -> NSScreen? {
    let list =
        CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]]
        ?? []
    let frames = list.filter { $0[kCGWindowOwnerPID as String] as? Int == pid }
        .compactMap {
            ($0[kCGWindowBounds as String] as? NSDictionary).flatMap { CGRect(dictionaryRepresentation: $0) }
        }
    guard let f = frames.max(by: { $0.width * $0.height < $1.width * $1.height }), f.width > 300, f.height > 200 else {
        return nil
    }
    func shared(_ s: NSScreen) -> CGFloat {
        let r = CGDisplayBounds(s.number).intersection(f)
        return r.isNull ? 0 : r.width * r.height
    }
    return NSScreen.screens.max { shared($0) < shared($1) }
}

extension NSScreen {
    var number: CGDirectDisplayID {
        deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? CGDirectDisplayID ?? 0
    }
    /// The same id as in displays.swift.
    var key: String {
        "\(CGDisplayVendorNumber(number))-\(CGDisplayModelNumber(number))-\(CGDisplaySerialNumber(number))"
    }
}
