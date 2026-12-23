import AppKit
import CoreGraphics
import Foundation

// displays -> JSON list of connected monitors

func ids() -> [CGDirectDisplayID] {
    var n: UInt32 = 0
    CGGetActiveDisplayList(0, nil, &n)
    var l = [CGDirectDisplayID](repeating: 0, count: Int(n))
    CGGetActiveDisplayList(n, &l, &n)
    return Array(l.prefix(Int(n)))
}

// Display numbers can change between connections; vendor, model and serial do not.
func key(_ d: CGDirectDisplayID) -> String {
    "\(CGDisplayVendorNumber(d))-\(CGDisplayModelNumber(d))-\(CGDisplaySerialNumber(d))"
}

let names = Dictionary(
    NSScreen.screens.compactMap { s in
        (s.deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? CGDirectDisplayID).map {
            ($0, s.localizedName)
        }
    }, uniquingKeysWith: { a, _ in a })
let list = ids().filter { CGDisplayMirrorsDisplay($0) == kCGNullDirectDisplay }.map { d -> [String: Any] in
    let b = CGDisplayBounds(d)
    return [
        "id": key(d), "name": names[d] ?? "", "x": Int(b.minX), "y": Int(b.minY), "width": Int(b.width),
        "height": Int(b.height),
        "main": CGDisplayIsMain(d) != 0, "builtin": CGDisplayIsBuiltin(d) != 0,
    ]
}
print(String(data: try! JSONSerialization.data(withJSONObject: list, options: [.sortedKeys]), encoding: .utf8)!)
