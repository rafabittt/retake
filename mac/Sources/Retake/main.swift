// Retake for Mac: opens the Retake dashboard in its own window, with a Dock icon.
// The review engine is the Python package bundled in Contents/Resources/engine (standard library only).
// If Retake is already running on this Mac (for example as a login service), the app just shows it.
// Quitting the app does not stop the server, so client links keep working.

import AppKit
import Sparkle
import WebKit

let isPT = Locale.preferredLanguages.first?.lowercased().hasPrefix("pt") ?? false
func tr(_ en: String, _ pt: String) -> String { isPT ? pt : en }

let repoURL = URL(string: "https://github.com/rafabittt/retake")!
let siteURL = URL(string: "https://rafabittt.github.io/retake/")!

// MARK: - Engine (the Python package)

enum EngineError: Error {
    case noPython
    case failed(String)
}

enum Engine {
    static var enginePath: String { (Bundle.main.resourcePath ?? "") + "/engine" }

    static var environment: [String: String] {
        var env = ProcessInfo.processInfo.environment
        // apps opened from Finder get a short PATH; ffmpeg and cloudflared usually live in Homebrew
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + (env["PATH"] ?? "/usr/bin:/bin:/usr/sbin:/sbin")
        env["PYTHONPATH"] = enginePath
        env["PYTHONDONTWRITEBYTECODE"] = "1"  // never write into the signed app
        env["PYTHONNOUSERSITE"] = "1"
        return env
    }

    @discardableResult
    static func run(_ exe: String, _ args: [String], env: [String: String]? = nil) -> (status: Int32, out: String, err: String) {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: exe)
        p.arguments = args
        if let env { p.environment = env }
        let out = Pipe(), err = Pipe()
        p.standardOutput = out
        p.standardError = err
        p.standardInput = FileHandle.nullDevice
        do { try p.run() } catch { return (-1, "", error.localizedDescription) }
        // read before waiting, so a full pipe never blocks the child
        let o = out.fileHandleForReading.readDataToEndOfFile()
        let e = err.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        return (p.terminationStatus, String(decoding: o, as: UTF8.self), String(decoding: e, as: UTF8.self))
    }

    static var developerToolsInstalled: Bool { run("/usr/bin/xcode-select", ["-p"]).status == 0 }

    /// First Python 3.9+ on this Mac. /usr/bin/python3 only counts when Apple's developer tools are installed,
    /// otherwise it is a stub that opens an install window.
    static func python() -> String? {
        var candidates = ["/opt/homebrew/bin/python3", "/usr/local/bin/python3"]
        if developerToolsInstalled { candidates.append("/usr/bin/python3") }
        for path in candidates where FileManager.default.isExecutableFile(atPath: path) {
            if run(path, ["-c", "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)"]).status == 0 {
                return path
            }
        }
        return nil
    }

    /// Starts the server if needed and returns the private dashboard address (signs this window in as the owner).
    static func ownerURL() throws -> URL {
        guard let py = python() else { throw EngineError.noPython }
        let r = run(py, ["-m", "retake", "open", "--print-url"], env: environment)
        let line = r.out.split(separator: "\n").last { $0.hasPrefix("http") }.map(String.init)
        guard r.status == 0, let line, let url = URL(string: line) else {
            let msg = (r.err.isEmpty ? r.out : r.err).trimmingCharacters(in: .whitespacesAndNewlines)
            throw EngineError.failed(String(msg.suffix(600)))
        }
        return url
    }
}

// MARK: - Windows

/// Same Retake server: localhost or 127.0.0.1 on the dashboard's port.
func isLocal(_ url: URL?, port: Int?) -> Bool {
    guard let url, let host = url.host, ["localhost", "127.0.0.1"].contains(host) else { return false }
    return port == nil || url.port == port
}

final class WebWindow: NSObject, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate {
    let window: NSWindow
    let web: WKWebView
    private var titleObservation: NSKeyValueObservation?
    weak var app: AppDelegate?

    init(app: AppDelegate, configuration: WKWebViewConfiguration, autosave: String?) {
        self.app = app
        web = WKWebView(frame: .zero, configuration: configuration)
        web.allowsBackForwardNavigationGestures = true
        web.allowsMagnification = true
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1180, height: 800),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        super.init()
        window.title = "Retake"
        window.minSize = NSSize(width: 720, height: 520)
        window.contentView = web
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.tabbingMode = .preferred
        if let autosave, !window.setFrameUsingName(autosave) { window.center() }
        if let autosave { window.setFrameAutosaveName(autosave) }
        if autosave == nil { window.center() }
        web.navigationDelegate = self
        web.uiDelegate = self
        titleObservation = web.observe(\.title, options: [.new]) { [weak self] web, _ in
            if let t = web.title, !t.isEmpty { self?.window.title = t }
        }
    }

    func show() { window.makeKeyAndOrderFront(nil) }

    func windowWillClose(_ notification: Notification) { app?.closed(self) }

    // links to other sites open in the normal browser
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if url.scheme == "about" || url.scheme == "data" || isLocal(url, port: app?.port) {
            return decisionHandler(.allow)
        }
        if ["http", "https", "mailto"].contains(url.scheme ?? "") { NSWorkspace.shared.open(url) }
        decisionHandler(.cancel)
    }

    // target="_blank": Retake pages open in a new window of the app, the rest in the browser
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        guard let url = action.request.url else { return nil }
        if isLocal(url, port: app?.port), let app {
            let w = app.newWindow(configuration: configuration, autosave: nil)
            w.show()
            return w.web
        }
        NSWorkspace.shared.open(url)
        return nil
    }

    func webViewDidClose(_ webView: WKWebView) { window.close() }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert()
        a.messageText = message
        a.beginSheetModal(for: window) { _ in completionHandler() }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert()
        a.messageText = message
        a.addButton(withTitle: "OK")
        a.addButton(withTitle: tr("Cancel", "Cancelar"))
        a.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn) }
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (String?) -> Void) {
        let a = NSAlert()
        a.messageText = prompt
        let field = NSTextField(frame: NSRect(x: 0, y: 0, width: 360, height: 24))
        field.stringValue = defaultText ?? ""
        a.accessoryView = field
        a.addButton(withTitle: "OK")
        a.addButton(withTitle: tr("Cancel", "Cancelar"))
        a.window.initialFirstResponder = field
        a.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn ? field.stringValue : nil) }
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseDirectories = parameters.allowsDirectories
        panel.beginSheetModal(for: window) { completionHandler($0 == .OK ? panel.urls : nil) }
    }
}

// MARK: - App

final class AppDelegate: NSObject, NSApplicationDelegate, WKScriptMessageHandler {
    private var windows: [WebWindow] = []
    private var ownerURL: URL?
    var port: Int? { ownerURL?.port }
    /// Updates through Sparkle: reads appcast.xml on GitHub and checks by itself once a day.
    private let updater = SPUStandardUpdaterController(startingUpdater: true, updaterDelegate: nil, userDriverDelegate: nil)
    private lazy var configuration: WKWebViewConfiguration = {
        let c = WKWebViewConfiguration()
        c.websiteDataStore = .default()
        c.preferences.isElementFullscreenEnabled = true
        c.mediaTypesRequiringUserActionForPlayback = []
        // a "Choose…" button next to the folder field of the dashboard
        let js = """
        (() => {
          const f = document.getElementById('pFolder');
          if (!f || f.dataset.retakeApp) return;
          f.dataset.retakeApp = '1';
          const b = document.createElement('button');
          b.type = 'button'; b.className = 'btn';
          b.textContent = \(isPT ? "'Escolher pasta…'" : "'Choose folder…'");
          b.onclick = () => window.webkit.messageHandlers.retake.postMessage('pickFolder');
          f.after(b);
          const st = document.createElement('style');
          st.textContent = '@media (min-width: 701px) { .newp .fields { grid-template-columns: 1fr 2fr auto auto; } }';
          document.head.append(st);
        })();
        """
        c.userContentController.addUserScript(WKUserScript(source: js, injectionTime: .atDocumentEnd, forMainFrameOnly: true))
        c.userContentController.add(self, name: "retake")
        return c
    }()

    func applicationDidFinishLaunching(_ notification: Notification) {
        buildMenu()
        StarPrompt.noteLaunch()
        let w = newWindow(configuration: configuration, autosave: "RetakeMain")
        w.web.loadHTMLString(Self.loadingPage, baseURL: nil)
        w.show()
        NSApp.activate(ignoringOtherApps: true)
        connect(w)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag { openDashboard(nil) }
        return true
    }

    func newWindow(configuration: WKWebViewConfiguration, autosave: String?) -> WebWindow {
        let w = WebWindow(app: self, configuration: configuration, autosave: autosave)
        windows.append(w)
        return w
    }

    func closed(_ w: WebWindow) { windows.removeAll { $0 === w } }

    private func connect(_ w: WebWindow) {
        DispatchQueue.global(qos: .userInitiated).async {
            let result = Result { try Engine.ownerURL() }
            DispatchQueue.main.async {
                switch result {
                case .success(let url):
                    self.ownerURL = url
                    w.web.load(URLRequest(url: url))
                    StarPrompt.showIfDue()
                case .failure(let error):
                    self.showError(error, in: w)
                }
            }
        }
    }

    private func showError(_ error: Error, in w: WebWindow) {
        let a = NSAlert()
        a.alertStyle = .warning
        if case EngineError.noPython = error {
            a.messageText = tr("Retake needs Python 3", "O Retake precisa do Python 3")
            a.informativeText = tr(
                "It comes with Apple's free developer tools. Click Install, wait for it to finish, then open Retake again.",
                "Ele vem nas ferramentas de desenvolvedor grátis da Apple. Clique em Instalar, espere terminar e abra o Retake de novo.")
            a.addButton(withTitle: tr("Install", "Instalar"))
            a.addButton(withTitle: tr("Quit", "Sair"))
            a.beginSheetModal(for: w.window) { r in
                if r == .alertFirstButtonReturn { Engine.run("/usr/bin/xcode-select", ["--install"]) }
                NSApp.terminate(nil)
            }
            return
        }
        a.messageText = tr("Retake could not start", "O Retake não conseguiu abrir")
        if case EngineError.failed(let msg) = error { a.informativeText = msg }
        a.addButton(withTitle: tr("Try again", "Tentar de novo"))
        a.addButton(withTitle: tr("Quit", "Sair"))
        a.beginSheetModal(for: w.window) { r in
            if r == .alertFirstButtonReturn { self.connect(w) } else { NSApp.terminate(nil) }
        }
    }

    // "Choose folder…" in the dashboard
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        if message.body as? String == "connectAgents" {
            return AgentConnect.present(over: message.webView?.window)
        }
        guard message.body as? String == "pickFolder", let web = message.webView,
              let window = web.window else { return }
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.prompt = tr("Choose", "Escolher")
        panel.message = tr("Choose the folder with the videos for this project",
                           "Escolha a pasta com os vídeos deste projeto")
        panel.beginSheetModal(for: window) { r in
            guard r == .OK, let url = panel.url,
                  let path = try? String(data: JSONEncoder().encode(url.path), encoding: .utf8),
                  let name = try? String(data: JSONEncoder().encode(url.lastPathComponent), encoding: .utf8) else { return }
            // wrapped in a function: a top-level `const` would clash on the second pick
            web.evaluateJavaScript("""
            (() => {
              document.getElementById('pFolder').value = \(path);
              const t = document.getElementById('pTitle'); if (!t.value) t.value = \(name);
            })(); 0
            """)
        }
    }

    // MARK: menu actions

    @objc func openDashboard(_ sender: Any?) {
        let w = newWindow(configuration: configuration, autosave: windows.isEmpty ? "RetakeMain" : nil)
        if let ownerURL {
            w.web.load(URLRequest(url: ownerURL))
        } else {
            w.web.loadHTMLString(Self.loadingPage, baseURL: nil)
            connect(w)
        }
        w.show()
    }

    @objc func openInBrowser(_ sender: Any?) {
        if let ownerURL { NSWorkspace.shared.open(ownerURL) }
    }

    @objc func connectAgents(_ sender: Any?) { AgentConnect.present(over: NSApp.keyWindow) }

    @objc func openRepo(_ sender: Any?) { NSWorkspace.shared.open(repoURL) }
    @objc func openSite(_ sender: Any?) { NSWorkspace.shared.open(siteURL) }

    @objc func about(_ sender: Any?) {
        let credits = NSMutableAttributedString(string: tr("Frame-accurate video review between people and AI agents.\n",
                                                           "Revisão de vídeo quadro a quadro entre pessoas e agentes de IA.\n"),
                                                attributes: [.font: NSFont.systemFont(ofSize: 11)])
        credits.append(NSAttributedString(string: "by rafabittt",
                                          attributes: [.link: URL(string: "https://github.com/rafabittt")!,
                                                       .font: NSFont.systemFont(ofSize: 11)]))
        let style = NSMutableParagraphStyle(); style.alignment = .center
        credits.addAttribute(.paragraphStyle, value: style, range: NSRange(location: 0, length: credits.length))
        NSApp.orderFrontStandardAboutPanel(options: [.credits: credits])
        NSApp.activate(ignoringOtherApps: true)
    }

    private func buildMenu() {
        let main = NSMenu()
        func item(_ title: String, _ action: Selector?, _ key: String = "", _ mods: NSEvent.ModifierFlags = .command,
                  target: AnyObject? = nil) -> NSMenuItem {
            let i = NSMenuItem(title: title, action: action, keyEquivalent: key)
            i.keyEquivalentModifierMask = mods
            i.target = target
            return i
        }
        func submenu(_ title: String, _ items: [NSMenuItem]) -> NSMenu {
            let m = NSMenu(title: title)
            items.forEach(m.addItem)
            let host = NSMenuItem(title: title, action: nil, keyEquivalent: "")
            host.submenu = m
            main.addItem(host)
            return m
        }
        _ = submenu("Retake", [
            item(tr("About Retake", "Sobre o Retake"), #selector(about(_:)), target: self),
            item(tr("Check for Updates…", "Procurar Atualizações…"),
                 #selector(SPUStandardUpdaterController.checkForUpdates(_:)), target: updater),
            .separator(),
            item(tr("Connect Claude…", "Conectar o Claude…"), #selector(connectAgents(_:)), target: self),
            .separator(),
            item(tr("Hide Retake", "Ocultar Retake"), #selector(NSApplication.hide(_:)), "h"),
            item(tr("Hide Others", "Ocultar Outros"), #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
            item(tr("Show All", "Mostrar Tudo"), #selector(NSApplication.unhideAllApplications(_:))),
            .separator(),
            item(tr("Quit Retake", "Encerrar Retake"), #selector(NSApplication.terminate(_:)), "q"),
        ])
        _ = submenu(tr("File", "Arquivo"), [
            item(tr("New Window", "Nova Janela"), #selector(openDashboard(_:)), "n", target: self),
            item(tr("Close Window", "Fechar Janela"), #selector(NSWindow.performClose(_:)), "w"),
        ])
        _ = submenu(tr("Edit", "Editar"), [
            item(tr("Undo", "Desfazer"), Selector(("undo:")), "z"),
            item(tr("Redo", "Refazer"), Selector(("redo:")), "z", [.command, .shift]),
            .separator(),
            item(tr("Cut", "Recortar"), #selector(NSText.cut(_:)), "x"),
            item(tr("Copy", "Copiar"), #selector(NSText.copy(_:)), "c"),
            item(tr("Paste", "Colar"), #selector(NSText.paste(_:)), "v"),
            item(tr("Select All", "Selecionar Tudo"), #selector(NSText.selectAll(_:)), "a"),
        ])
        _ = submenu(tr("View", "Visualizar"), [
            item(tr("Reload", "Recarregar"), #selector(WKWebView.reload(_:)), "r"),
            item(tr("Back", "Voltar"), #selector(WKWebView.goBack(_:)), "["),
            item(tr("Forward", "Avançar"), #selector(WKWebView.goForward(_:)), "]"),
            .separator(),
            item(tr("Open in Browser", "Abrir no Navegador"), #selector(openInBrowser(_:)), "b", [.command, .option], target: self),
            .separator(),
            item(tr("Enter Full Screen", "Entrar em Tela Cheia"), #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control]),
        ])
        let windowMenu = submenu(tr("Window", "Janela"), [
            item(tr("Minimize", "Minimizar"), #selector(NSWindow.performMiniaturize(_:)), "m"),
            item("Zoom", #selector(NSWindow.performZoom(_:))),
            .separator(),
            item(tr("Bring All to Front", "Trazer Todas para a Frente"), #selector(NSApplication.arrangeInFront(_:))),
        ])
        let helpMenu = submenu(tr("Help", "Ajuda"), [
            item(tr("Retake Website", "Site do Retake"), #selector(openSite(_:)), target: self),
            item(tr("Retake on GitHub", "Retake no GitHub"), #selector(openRepo(_:)), target: self),
        ])
        NSApp.mainMenu = main
        NSApp.windowsMenu = windowMenu
        NSApp.helpMenu = helpMenu
    }

    static let loadingPage = """
    <!doctype html><meta charset="utf-8"><style>
    body{margin:0;height:100vh;display:grid;place-items:center;font:15px -apple-system,system-ui,sans-serif;
    background:#F0F0F3;color:#5E5E63}@media(prefers-color-scheme:dark){body{background:#111113;color:#A1A1A6}}
    </style><p>\(tr("Opening Retake…", "Abrindo o Retake…"))</p>
    """
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
