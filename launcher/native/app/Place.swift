import Cocoa

/// The folder for Windows games: asked once at the first start, remembered by the Python side (place.py).
final class Place {
    private let python: URL, code: URL
    private let uk = Locale.preferredLanguages.first?.hasPrefix("uk") ?? false
    init(python: URL, code: URL) {
        self.python = python
        self.code = code
    }
    private func tr(_ uk: String, _ en: String) -> String { self.uk ? uk : en }

    private func ask(_ args: [String]) -> [String: String] {
        let p = Process()
        let out = Pipe()
        p.executableURL = python
        p.arguments = ["-m", "gamedeck.place"] + args
        p.currentDirectoryURL = code
        p.environment = ProcessInfo.processInfo.environment.merging(["PYTHONDONTWRITEBYTECODE": "1"]) { $1 }
        p.standardOutput = out
        guard (try? p.run()) != nil else { return [:] }
        let data = out.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        return (try? JSONSerialization.jsonObject(with: data) as? [String: String]) ?? [:]
    }

    /// True once there is a folder; false when the person chose to quit.
    func ready() -> Bool {
        var note = ""
        while true {
            let now = ask(["state"])
            guard let state = now["state"], let folder = now["folder"] else {
                return true  // The server will say what is wrong.
            }
            if state == "chosen" { return true }
            let lost = state == "missing"
            let a = NSAlert()
            let shown = (folder as NSString).abbreviatingWithTildeInPath
            a.messageText =
                lost
                ? tr("Теки з іграми немає на місці", "The games folder is not there")
                : tr("Де зберігати Windows-ігри?", "Where should Windows games live?")
            a.informativeText =
                note
                + (lost
                    ? shown + "\n\n"
                        + tr(
                            "Якщо вона на зовнішньому диску, під'єднай його.",
                            "If it is on an external disk, connect it.")
                    : tr(
                        "McGames тримає все в одній теці: Windows, ігри, збереження, налаштування. Велика гра займає 50-150 ГБ.",
                        "McGames keeps everything in one folder: Windows, games, saves, settings. "
                            + "A big game takes 50-150 GB."
                    )
                        + "\n\n" + shown + "\n" + free(folder))
            a.addButton(
                withTitle: lost ? tr("Спробувати ще раз", "Try Again") : tr("Створити цю теку", "Create This Folder"))
            a.addButton(withTitle: tr("Обрати іншу…", "Choose Another…"))
            a.addButton(withTitle: tr("Вийти", "Quit"))
            note = ""
            switch a.runModal() {
            case .alertFirstButtonReturn: if !lost { note = take(folder) }
            case .alertSecondButtonReturn: if let other = pick() { note = take(other) }
            default: return false
            }
        }
    }

    private func take(_ folder: String) -> String {
        switch ask(["choose", folder])["error"] {
        case nil: return ""
        case "cloud":
            return tr(
                "Тека в iCloud не підходить: вона вивантажувала б ігри в хмару.",
                "A folder in iCloud does not fit: it would send the games to the cloud.") + "\n\n"
        case "no_links":
            return tr(
                "Цей диск не підходить для Windows. Потрібен формат APFS або Mac OS Extended.",
                "This disk does not fit Windows. It has to be APFS or Mac OS Extended.") + "\n\n"
        default: return tr("У цю теку не можна записувати.", "This folder cannot be written to.") + "\n\n"
        }
    }

    private func pick() -> String? {
        let p = NSOpenPanel()
        p.canChooseDirectories = true
        p.canChooseFiles = false
        p.canCreateDirectories = true
        p.prompt = tr("Обрати", "Choose")
        p.message = tr(
            "Якщо тека не порожня, усередині з'явиться Games Windows.",
            "If the folder is not empty, Games Windows will be created inside it.")
        return p.runModal() == .OK ? p.url?.path : nil
    }

    private func free(_ folder: String) -> String {
        let above = URL(fileURLWithPath: folder).deletingLastPathComponent()
        guard
            let n = try? above.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey])
                .volumeAvailableCapacityForImportantUsage
        else { return "" }
        return tr("Вільно: ", "Free: ") + ByteCountFormatter.string(fromByteCount: n, countStyle: .file)
    }
}
