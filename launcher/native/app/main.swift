// Starts the window. Everything it does is in App.swift.

import Cocoa

let app = NSApplication.shared
let delegate = App()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
