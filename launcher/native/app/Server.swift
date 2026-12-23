import Foundation

/// The Python side: starts it, asks it, tells it. Nothing here knows about windows.
final class Server {
    private var process: Process?
    private let toServer = Pipe()
    private var base = "", token = ""
    var page: URL { URL(string: "\(base)/#\(token)")! }
    func owns(_ u: URL) -> Bool { !base.isEmpty && u.absoluteString.hasPrefix(base) }

    /// `ready` once it answers, `stopped` if it ends by itself. False = it could not be started at all.
    func start(_ python: URL, in dir: URL, ready: @escaping () -> Void, stopped: @escaping () -> Void) -> Bool {
        let p = Process()
        let out = Pipe()
        p.executableURL = python
        p.arguments = ["-m", "gamedeck", "serve"]
        p.currentDirectoryURL = dir
        // The app is sealed by its signature: nothing may be written into it. Its own path is needed to remove it.
        p.environment = ProcessInfo.processInfo.environment.merging([
            "PYTHONDONTWRITEBYTECODE": "1", "MCGAMES_APP": Bundle.main.bundlePath,
        ]) { $1 }
        p.standardOutput = out
        p.standardInput = toServer
        out.fileHandleForReading.readabilityHandler = { h in
            guard let j = try? JSONSerialization.jsonObject(with: h.availableData) as? [String: Any],
                let port = j["port"] as? Int, let token = j["token"] as? String
            else { return }
            h.readabilityHandler = nil
            DispatchQueue.main.async {
                (self.base, self.token) = ("http://127.0.0.1:\(port)", token)
                ready()
            }
        }
        p.terminationHandler = { _ in DispatchQueue.main.async(execute: stopped) }
        do { try p.run() } catch { return false }
        process = p
        return true
    }

    /// The server holds our end of this pipe and quits when it closes.
    func stop() {
        process?.terminationHandler = nil
        try? toServer.fileHandleForWriting.close()
    }

    private func request(_ path: String) -> URLRequest {
        var r = URLRequest(url: URL(string: base + "/api/" + path)!)
        r.setValue(token, forHTTPHeaderField: "X-Token")
        return r
    }

    func live(_ done: @escaping ([String: Any]) -> Void) {
        URLSession.shared.dataTask(with: request("live")) { d, r, _ in
            let ok = (r as? HTTPURLResponse)?.statusCode == 200
            guard ok, let d, let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any] else { return }
            DispatchQueue.main.async { done(j) }
        }.resume()
    }

    func post(_ path: String, _ body: [String: Any] = [:], then: @escaping () -> Void = {}) {
        var r = request(path)
        r.httpMethod = "POST"
        r.httpBody = try? JSONSerialization.data(withJSONObject: body)
        URLSession.shared.dataTask(with: r) { _, _, _ in DispatchQueue.main.async(execute: then) }.resume()
    }
}
