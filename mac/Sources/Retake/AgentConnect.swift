// "Connect Claude…": adds Retake's MCP server to Claude Code and the Claude app, so an AI agent can make review
// links, read notes and publish versions by itself instead of clicking this window.

import AppKit

enum AgentConnect {
    /// Contents/Resources/bin/retake inside this app (see mac/Resources/retake).
    static var commandPath: String { (Bundle.main.resourcePath ?? "") + "/bin/retake" }
    static var shellCommand: String { "'\(commandPath)' mcp" }
    static var claudeCodeCommand: String { "claude mcp add --scope user retake -- \(shellCommand)" }

    /// A copy opened from the disk image or a quarantine folder moves, so the agent would lose it.
    static var appIsInstalled: Bool {
        let p = Bundle.main.bundlePath
        return !p.hasPrefix("/Volumes/") && !p.contains("/AppTranslocation/")
    }

    static func claudeCLI() -> String? {
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        return ["\(home)/.local/bin/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude", "\(home)/.claude/local/claude"]
            .first { FileManager.default.isExecutableFile(atPath: $0) }
    }

    static var desktopConfig: URL {
        FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/Claude/claude_desktop_config.json")
    }

    /// Claude Code: `claude mcp add --scope user retake -- …/bin/retake mcp` (replaces an older entry).
    static func addToClaudeCode() -> Bool? {
        guard let cli = claudeCLI() else { return nil }
        var env = Engine.environment
        env["PATH"] = (cli as NSString).deletingLastPathComponent + ":" + (env["PATH"] ?? "")
        Engine.run(cli, ["mcp", "remove", "--scope", "user", "retake"], env: env)
        return Engine.run(cli, ["mcp", "add", "--scope", "user", "retake", "--", commandPath, "mcp"], env: env).status == 0
    }

    /// Claude app: adds `retake` under mcpServers in claude_desktop_config.json and keeps everything else.
    static func addToClaudeApp() -> Bool? {
        let dir = desktopConfig.deletingLastPathComponent()
        guard FileManager.default.fileExists(atPath: dir.path) else { return nil }
        var root: [String: Any] = [:]
        if let data = try? Data(contentsOf: desktopConfig), !data.isEmpty {
            guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return false }
            root = obj
        }
        var servers = root["mcpServers"] as? [String: Any] ?? [:]
        servers["retake"] = ["command": commandPath, "args": ["mcp"]]
        root["mcpServers"] = servers
        guard let out = try? JSONSerialization.data(withJSONObject: root, options: [.prettyPrinted, .sortedKeys]) else { return false }
        return (try? out.write(to: desktopConfig, options: .atomic)) != nil
    }

    static func present(over window: NSWindow?) {
        let a = NSAlert()
        a.messageText = tr("Connect Claude to Retake", "Conectar o Claude ao Retake")
        a.informativeText = tr(
            "Claude can then make review links, read the notes and publish new versions by itself, without clicking this window. "
            + "This adds Retake to Claude Code and to the Claude app on this Mac.\n\nOther AI agents: add an MCP server with this command:\n",
            "Assim o Claude cria links de revisão, lê as notas e publica versões novas sozinho, sem clicar nesta janela. "
            + "Isto adiciona o Retake ao Claude Code e ao app do Claude neste Mac.\n\nOutros agentes de IA: adicione um servidor MCP com este comando:\n")
            + shellCommand
        a.addButton(withTitle: tr("Connect", "Conectar"))
        a.addButton(withTitle: tr("Copy Command", "Copiar comando"))
        a.addButton(withTitle: tr("Cancel", "Cancelar"))
        let handle: (NSApplication.ModalResponse) -> Void = { r in
            switch r {
            case .alertFirstButtonReturn: connect(over: window)
            case .alertSecondButtonReturn:
                NSPasteboard.general.clearContents()
                NSPasteboard.general.setString(shellCommand, forType: .string)
            default: break
            }
        }
        if let window { a.beginSheetModal(for: window, completionHandler: handle) } else { handle(a.runModal()) }
    }

    private static func connect(over window: NSWindow?) {
        guard appIsInstalled else {
            return tell(tr("Move Retake to Applications first", "Mova o Retake para Aplicativos antes"),
                        tr("Drag Retake into the Applications folder, open it from there and connect again.",
                           "Arraste o Retake para a pasta Aplicativos, abra por lá e conecte de novo."), over: window)
        }
        DispatchQueue.global(qos: .userInitiated).async {
            let code = addToClaudeCode(), app = addToClaudeApp()
            DispatchQueue.main.async {
                var lines: [String] = []
                if code == true { lines.append(tr("Claude Code: connected.", "Claude Code: conectado.")) }
                if code == false { lines.append(tr("Claude Code: did not work. Run this in Terminal:\n", "Claude Code: não deu certo. Rode no Terminal:\n") + claudeCodeCommand) }
                if app == true { lines.append(tr("Claude app: connected. Quit and reopen Claude to see Retake.",
                                                 "App do Claude: conectado. Feche e abra o Claude de novo para ver o Retake.")) }
                if app == false { lines.append(tr("Claude app: could not edit its settings file.", "App do Claude: não deu para editar o arquivo de ajustes.")) }
                if lines.isEmpty {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(shellCommand, forType: .string)
                    lines.append(tr("Claude Code and the Claude app are not on this Mac. The command is copied: paste it in your agent's MCP settings.",
                                    "O Claude Code e o app do Claude não estão neste Mac. O comando foi copiado: cole nos ajustes de MCP do seu agente."))
                }
                let ok = code == true || app == true
                tell(ok ? tr("Claude is connected", "Claude conectado") : tr("Connect Claude", "Conectar o Claude"),
                     lines.joined(separator: "\n\n"), over: window)
            }
        }
    }

    private static func tell(_ title: String, _ text: String, over window: NSWindow?) {
        let a = NSAlert()
        a.messageText = title
        a.informativeText = text
        a.addButton(withTitle: "OK")
        if let window { a.beginSheetModal(for: window) } else { a.runModal() }
    }
}
