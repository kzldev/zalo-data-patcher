import AppKit
import Foundation

func openZalo() throws {
    let resources = Bundle.main.resourceURL!
    let process = Process()
    let errors = Pipe()
    process.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    process.arguments = [
        resources.appendingPathComponent("patcher.py").path,
        "launcher",
        resources.appendingPathComponent("location.json").path,
    ]
    process.standardError = errors
    try process.run()
    let data = errors.fileHandleForReading.readDataToEndOfFile()
    process.waitUntilExit()
    if process.terminationStatus != 0 {
        let details = String(decoding: data, as: UTF8.self)
        throw NSError(domain: "Kzldev", code: Int(process.terminationStatus),
                      userInfo: [NSLocalizedDescriptionKey: details])
    }
}

do {
    try openZalo()
    for app in NSRunningApplication.runningApplications(withBundleIdentifier: "dev.kzldev.zalodata.copy") {
        _ = app.activate(options: [.activateAllWindows])
    }
} catch {
    NSApplication.shared.setActivationPolicy(.accessory)
    NSApplication.shared.activate(ignoringOtherApps: true)
    let alert = NSAlert()
    alert.messageText = "Mở Zalo DATA"
    alert.informativeText = error.localizedDescription
    alert.runModal()
}
