import Cocoa
import WebKit

/// The launcher's page. A right click offers only editing, and only in a text field: no browser items.
final class PageView: WKWebView {
    var names = ["Cut", "Copy", "Paste"]

    override func willOpenMenu(_ menu: NSMenu, with event: NSEvent) {
        menu.removeAllItems()
        for (name, action) in zip(
            names, [#selector(NSText.cut(_:)), #selector(NSText.copy(_:)), #selector(NSText.paste(_:))])
        {
            menu.addItem(NSMenuItem(title: name, action: action, keyEquivalent: ""))
        }
    }
}

/// Links lead to the browser; the window itself never leaves the launcher's page.
final class PageRules: NSObject, WKNavigationDelegate, WKUIDelegate {
    let own: (URL) -> Bool
    init(own: @escaping (URL) -> Bool) { self.own = own }

    func webView(
        _ w: WKWebView, decidePolicyFor a: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        guard let u = a.request.url, a.targetFrame?.isMainFrame ?? true, !own(u) else { return decisionHandler(.allow) }
        if u.scheme == "https" { NSWorkspace.shared.open(u) }
        decisionHandler(.cancel)
    }

    func webView(
        _ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction,
        windowFeatures f: WKWindowFeatures
    ) -> WKWebView? {
        if let u = a.request.url, u.scheme == "https" { NSWorkspace.shared.open(u) }
        return nil
    }

    /// The page's own process ended, for example when memory ran out: show the page again instead of an empty window.
    func webViewWebContentProcessDidTerminate(_ w: WKWebView) { w.reload() }
}
