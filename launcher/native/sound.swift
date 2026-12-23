import AVFoundation
import CoreAudio
import Foundation

// sound                -> JSON list of sound devices
// sound play <id>      -> two short soft tones on that device
// sound listen <id>    -> records 3 seconds, keeps nothing, prints the loudest level from 0 to 100

func address(_ s: AudioObjectPropertySelector, _ scope: AudioObjectPropertyScope = kAudioObjectPropertyScopeGlobal)
    -> AudioObjectPropertyAddress
{ AudioObjectPropertyAddress(mSelector: s, mScope: scope, mElement: kAudioObjectPropertyElementMain) }

func text(_ d: AudioObjectID, _ s: AudioObjectPropertySelector) -> String {
    var a = address(s)
    var value: Unmanaged<CFString>?
    var size = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
    return AudioObjectGetPropertyData(d, &a, 0, nil, &size, &value) == 0
        ? value?.takeRetainedValue() as String? ?? "" : ""
}

func number(_ d: AudioObjectID, _ s: AudioObjectPropertySelector) -> UInt32 {
    var a = address(s)
    var value: UInt32 = 0
    var size: UInt32 = 4
    AudioObjectGetPropertyData(d, &a, 0, nil, &size, &value)
    return value
}

func list(_ d: AudioObjectID, _ s: AudioObjectPropertySelector, _ scope: AudioObjectPropertyScope) -> [UInt32] {
    var a = address(s, scope)
    var size: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(d, &a, 0, nil, &size) == 0, size > 0 else { return [] }
    var values = [UInt32](repeating: 0, count: Int(size) / 4)
    AudioObjectGetPropertyData(d, &a, 0, nil, &size, &values)
    return values
}

let system = AudioObjectID(kAudioObjectSystemObject)
let devices = list(system, kAudioHardwarePropertyDevices, kAudioObjectPropertyScopeGlobal)

func use(_ unit: AUAudioUnit, _ id: String) {
    guard let d = devices.first(where: { text($0, kAudioDevicePropertyDeviceUID) == id }) else { exit(2) }
    do { try unit.setDeviceID(d) } catch { exit(3) }
}

func play(_ id: String) throws {
    let engine = AVAudioEngine()
    let player = AVAudioPlayerNode()
    use(engine.outputNode.auAudioUnit, id)
    let format = AVAudioFormat(standardFormatWithSampleRate: 48000, channels: 2)!
    let frames = 38400
    let tones = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(frames))!
    tones.frameLength = tones.frameCapacity
    for i in 0..<frames {
        let part = i % 19200
        let t = Double(part) / 48000
        let tone = sin(2 * .pi * (i < 19200 ? 523.25 : 783.99) * t) * exp(-7 * t) * min(1, t * 200)
        for c in 0..<2 { tones.floatChannelData![c][i] = Float(tone * 0.25) }
    }
    engine.attach(player)
    engine.connect(player, to: engine.mainMixerNode, format: format)
    try engine.start()
    player.scheduleBuffer(tones)
    player.play()
    Thread.sleep(forTimeInterval: 1.1)
}

func listen(_ id: String) throws -> Int {
    let engine = AVAudioEngine()
    use(engine.inputNode.auAudioUnit, id)
    var peak: Float = 0
    engine.inputNode.installTap(onBus: 0, bufferSize: 4096, format: nil) { b, _ in
        for c in 0..<Int(b.format.channelCount) {
            for i in 0..<Int(b.frameLength) { peak = max(peak, abs(b.floatChannelData?[c][i] ?? 0)) }
        }
    }
    try engine.start()
    Thread.sleep(forTimeInterval: 3)
    engine.stop()
    return Int(min(1, peak) * 100)
}

let args = CommandLine.arguments
if args.count == 3 {
    do {
        if args[1] == "play" { try play(args[2]) } else { print(try listen(args[2])) }
    } catch { exit(4) }
} else {
    let out = number(system, kAudioHardwarePropertyDefaultOutputDevice)
    let mic = number(system, kAudioHardwarePropertyDefaultInputDevice)
    let found = devices.filter { number($0, kAudioDevicePropertyIsHidden) == 0 }.map { d -> [String: Any] in
        [
            "id": text(d, kAudioDevicePropertyDeviceUID), "name": text(d, kAudioObjectPropertyName),
            "output": !list(d, kAudioDevicePropertyStreams, kAudioObjectPropertyScopeOutput).isEmpty,
            "input": !list(d, kAudioDevicePropertyStreams, kAudioObjectPropertyScopeInput).isEmpty,
            "main_output": d == out, "main_input": d == mic,
        ]
    }
    print(String(data: try! JSONSerialization.data(withJSONObject: found, options: [.sortedKeys]), encoding: .utf8)!)
}
