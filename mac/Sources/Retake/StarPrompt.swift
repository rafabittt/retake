import AppKit

/// Asks for a star on GitHub, at most three times in all and 30 days apart (same rules as TecTec and Legroom).
/// Retake can't see whether someone starred the repository (that would need their GitHub
/// sign-in), so it stops asking once they press "Star on GitHub" or "Don't ask again".
/// The first day of use is left alone.
///
/// The question comes as a sheet on the Retake window, a little while after the dashboard
/// opened, and only when Retake is in front with no other sheet or dialog open. If Retake is
/// in the background then, it waits until the person comes back to it: right after they
/// switch to Retake, not in the middle of typing a project name.
enum StarPrompt {
    static let repository = URL(string: "https://github.com/rafabittt/retake")!

    private static let firstSeenKey = "starPrompt.firstSeen"
    private static let lastShownKey = "starPrompt.lastShown"
    private static let timesShownKey = "starPrompt.timesShown"
    private static let doneKey = "starPrompt.done"
    /// `--star-prompt` on the command line: shows it once this run, ignoring the rules.
    private static let forced = CommandLine.arguments.contains("--star-prompt")
    private static var shownThisRun = false
    private static var waiting = false
    private static var activeObserver: NSObjectProtocol?

    /// Starts counting the first day of use. Call at launch.
    static func noteLaunch(now: Date = .now) {
        let defaults = UserDefaults.standard
        if defaults.object(forKey: firstSeenKey) == nil { defaults.set(now, forKey: firstSeenKey) }
    }

    /// Call when the dashboard has loaded. Waits `delay` seconds, then asks on the front Retake window if it's due.
    static func showIfDue(after delay: TimeInterval = 20) {
        guard due(), !waiting else { return }
        waiting = true
        DispatchQueue.main.asyncAfter(deadline: .now() + delay) { tryNow() }
    }

    private static func tryNow() {
        guard due() else { waiting = false; return }
        if !NSApp.isActive {
            // in the background: ask a moment after Retake comes to the front again
            guard activeObserver == nil else { return }
            activeObserver = NotificationCenter.default.addObserver(forName: NSApplication.didBecomeActiveNotification,
                                                                    object: nil, queue: .main) { _ in
                if let o = activeObserver { NotificationCenter.default.removeObserver(o) }
                activeObserver = nil
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { tryNow() }
            }
            return
        }
        guard NSApp.modalWindow == nil, let window = NSApp.keyWindow ?? NSApp.mainWindow,
              window.isVisible, window.attachedSheet == nil else {
            DispatchQueue.main.asyncAfter(deadline: .now() + 60) { tryNow() }   // busy: try again in a minute
            return
        }
        waiting = false
        shownThisRun = true
        show(on: window)
    }

    private static func due() -> Bool { forced ? !shownThisRun : (!shownThisRun && isDue()) }

    private static func isDue(now: Date = .now) -> Bool {
        let defaults = UserDefaults.standard
        if defaults.bool(forKey: doneKey) { return false }
        guard let firstSeen = defaults.object(forKey: firstSeenKey) as? Date else {
            defaults.set(now, forKey: firstSeenKey)
            return false
        }
        let lastShown = defaults.object(forKey: lastShownKey) as? Date
        return StarPromptSchedule.isDue(firstSeen: firstSeen, lastShown: lastShown,
                                        timesShown: StarPromptSchedule.timesShown(saved: defaults.object(forKey: timesShownKey) as? Int,
                                                                                                  firstSeen: firstSeen, lastShown: lastShown),
                                        now: now)
    }

    private static func show(on window: NSWindow) {
        let defaults = UserDefaults.standard
        let before = StarPromptSchedule.timesShown(saved: defaults.object(forKey: timesShownKey) as? Int,
                                                   firstSeen: defaults.object(forKey: firstSeenKey) as? Date,
                                                   lastShown: defaults.object(forKey: lastShownKey) as? Date)
        defaults.set(before + 1, forKey: timesShownKey)
        defaults.set(Date.now, forKey: lastShownKey)

        let alert = NSAlert()
        alert.messageText = tr("Enjoying Retake?", "Curtindo o Retake?")
        alert.informativeText = tr("Retake is free and open source. A star on GitHub helps more people find it.",
                                   "O Retake é grátis e de código aberto. Uma estrela no GitHub ajuda mais gente a encontrá-lo.")
        alert.addButton(withTitle: tr("Star on GitHub", "Dar uma estrela no GitHub"))
        alert.addButton(withTitle: tr("Not now", "Agora não"))
        alert.addButton(withTitle: tr("Don't ask again", "Não perguntar de novo"))

        alert.beginSheetModal(for: window) { response in
            switch response {
            case .alertFirstButtonReturn:
                UserDefaults.standard.set(true, forKey: doneKey)
                NSWorkspace.shared.open(repository)
            case .alertThirdButtonReturn:
                UserDefaults.standard.set(true, forKey: doneKey)
            default:
                break   // Not now: asks again in 30 days, three times in all
            }
        }
    }
}
