import Foundation

/// When Retake may ask for a star. Only dates and counts, so the tests can compile it on its own.
enum StarPromptSchedule {
    /// The rule: not on the first day, 30 days after the last time, three times in all.
    static func isDue(firstSeen: Date, lastShown: Date?, timesShown: Int, now: Date,
                      calendar: Calendar = .current) -> Bool {
        if timesShown >= 3 || calendar.isDate(firstSeen, inSameDayAs: now) { return false }
        guard let lastShown else { return true }
        guard let next = calendar.date(byAdding: .day, value: 30, to: lastShown) else { return false }
        return now >= next
    }

    /// Versions up to 0.4.2 asked once a day and didn't count, so without a saved
    /// count this is the most times they can have asked: once per day after the first.
    static func timesShown(saved: Int?, firstSeen: Date?, lastShown: Date?,
                           calendar: Calendar = .current) -> Int {
        if let saved { return saved }
        guard let lastShown else { return 0 }
        guard let firstSeen else { return 1 }
        let days = calendar.dateComponents([.day], from: calendar.startOfDay(for: firstSeen),
                                           to: calendar.startOfDay(for: lastShown)).day ?? 1
        return max(1, days)
    }
}
