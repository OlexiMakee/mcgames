import Foundation
import IOKit

// One JSON line per second: load, memory and temperatures. Needs no admin rights.

struct KeyInfo { var size: UInt32 = 0, type: UInt32 = 0, attributes: UInt8 = 0 }
struct Version { var major: UInt8 = 0, minor: UInt8 = 0, build: UInt8 = 0, reserved: UInt8 = 0, release: UInt16 = 0 }
struct Limits { var version: UInt16 = 0, length: UInt16 = 0, cpu: UInt32 = 0, gpu: UInt32 = 0, mem: UInt32 = 0 }
// Field order and padding mirror the AppleSMC driver's 80-byte request.
struct Request {
    var key: UInt32 = 0, version = Version(), limits = Limits(), info = KeyInfo(), padding: UInt16 = 0
    var result: UInt8 = 0, status: UInt8 = 0, command: UInt8 = 0, data32: UInt32 = 0
    var bytes: (UInt32, UInt32, UInt32, UInt32, UInt32, UInt32, UInt32, UInt32) = (0, 0, 0, 0, 0, 0, 0, 0)
}

final class SMC {
    private var port: io_connect_t = 0

    init?() {
        let s = IOServiceGetMatchingService(kIOMainPortDefault, IOServiceMatching("AppleSMC"))
        guard s != 0, IOServiceOpen(s, mach_task_self_, 0, &port) == kIOReturnSuccess else { return nil }
        IOObjectRelease(s)
    }

    private func call(_ r: Request) -> Request? {
        var input = r
        var out = Request()
        var size = MemoryLayout<Request>.stride
        let ok = IOConnectCallStructMethod(port, 2, &input, MemoryLayout<Request>.stride, &out, &size)
        return ok == kIOReturnSuccess && out.result == 0 ? out : nil
    }

    func float(_ name: String) -> Double? {
        var r = Request()
        r.key = name.utf8.reduce(0) { $0 << 8 | UInt32($1) }
        r.command = 9
        guard let info = call(r), info.info.type == 0x666C_7420 else { return nil }  // "flt "
        r.info.size = info.info.size
        r.command = 5
        guard let v = call(r) else { return nil }
        return Double(Float(bitPattern: v.bytes.0))
    }

    /// Hottest plausible core: idle cores report nonsense such as 0 or negative values.
    func hottest(_ names: [String]) -> Double? { names.compactMap(float).filter { $0 > 10 && $0 < 130 }.max() }
}

func chip() -> String {
    var size = 0
    sysctlbyname("machdep.cpu.brand_string", nil, &size, nil, 0)
    var b = [CChar](repeating: 0, count: size)
    sysctlbyname("machdep.cpu.brand_string", &b, &size, nil, 0)
    return String(cString: b)
}

// Sensor names differ per chip generation (list: exelban/stats, MIT). Unknown chip = no temperature, never a guess.
let m4 = chip().hasPrefix("Apple M4")
let cpuKeys =
    m4 ? ["Te05", "Te0S", "Te09", "Te0H", "Tp01", "Tp05", "Tp09", "Tp0D", "Tp0V", "Tp0Y", "Tp0b", "Tp0e"] : []
let gpuKeys = m4 ? ["Tg0G", "Tg0H", "Tg0K", "Tg0L", "Tg0d", "Tg0e", "Tg0j", "Tg0k"] : []

func ticks() -> (busy: Double, all: Double) {
    var info = host_cpu_load_info()
    var n = mach_msg_type_number_t(MemoryLayout<host_cpu_load_info>.size / 4)
    _ = withUnsafeMutablePointer(to: &info) {
        $0.withMemoryRebound(to: integer_t.self, capacity: Int(n)) {
            host_statistics(mach_host_self(), HOST_CPU_LOAD_INFO, $0, &n)
        }
    }
    let t = info.cpu_ticks
    let idle = Double(t.2)
    let busy = Double(t.0) + Double(t.1) + Double(t.3)
    return (busy, busy + idle)
}

/// Same formula as "Memory Used" in Activity Monitor: app + wired + compressed.
func ramUsedMB() -> Int {
    var vm = vm_statistics64()
    var n = mach_msg_type_number_t(MemoryLayout<vm_statistics64>.size / 4)
    _ = withUnsafeMutablePointer(to: &vm) {
        $0.withMemoryRebound(to: integer_t.self, capacity: Int(n)) {
            host_statistics64(mach_host_self(), HOST_VM_INFO64, $0, &n)
        }
    }
    let pages =
        Int(vm.internal_page_count) - Int(vm.purgeable_count) + Int(vm.wire_count) + Int(vm.compressor_page_count)
    return (pages * Int(getpagesize())) >> 20
}

func swapMB() -> Double {
    var s = xsw_usage()
    var size = MemoryLayout<xsw_usage>.size
    sysctlbyname("vm.swapusage", &s, &size, nil, 0)
    return Double(s.xsu_used) / 1_048_576
}

func gpu() -> (load: Int?, vramMB: Int?) {
    let s = IOServiceGetMatchingService(kIOMainPortDefault, IOServiceMatching("IOAccelerator"))
    defer { IOObjectRelease(s) }
    let p =
        IORegistryEntryCreateCFProperty(s, "PerformanceStatistics" as CFString, nil, 0)?.takeRetainedValue()
        as? [String: Any]
    return (p?["Device Utilization %"] as? Int, (p?["In use system memory"] as? Int).map { $0 >> 20 })
}

setvbuf(stdout, nil, _IOLBF, 0)
let smc = SMC()
var last = ticks()
while true {
    sleep(1)
    let now = ticks()
    let g = gpu()
    let thermal = ProcessInfo.processInfo.thermalState.rawValue
    var out: [String: Any] = [
        "cpu": Int(100 * (now.busy - last.busy) / max(1, now.all - last.all)), "ram_mb": ramUsedMB(),
        "swap_mb": swapMB().rounded(), "thermal": thermal >= 2,
    ]
    last = now
    out["gpu"] = g.load
    out["vram_mb"] = g.vramMB
    out["cpu_c"] = smc?.hottest(cpuKeys).map { Int($0.rounded()) }
    out["gpu_c"] = smc?.hottest(gpuKeys).map { Int($0.rounded()) }
    print(String(decoding: try! JSONSerialization.data(withJSONObject: out, options: .sortedKeys), as: UTF8.self))
    // The launcher reads our stdout; when it is gone nobody needs the numbers.
    if getppid() == 1 { exit(0) }
}
