// Makes Resources/AppIcon.icns from the same drawing as retake/web/icon.svg (frame + blue pin).
// Run from the mac/ folder: swift make-icon.swift
import AppKit

func render(_ px: Int) -> Data {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: px, pixelsHigh: px, bitsPerSample: 8, samplesPerPixel: 4,
                               hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    let s = CGFloat(px) / 1024
    // macOS icon grid: an 824 px body with a 100 px margin; the SVG is 64 units, y pointing down
    let t = NSAffineTransform()
    t.translateX(by: 100 * s, yBy: 924 * s)
    t.scaleX(by: 824 * s / 64, yBy: -824 * s / 64)
    t.concat()
    let ink = NSColor(srgbRed: 0x1D / 255, green: 0x1D / 255, blue: 0x1F / 255, alpha: 1)
    let paper = NSColor(srgbRed: 0xF5 / 255, green: 0xF5 / 255, blue: 0xF7 / 255, alpha: 1)
    let blue = NSColor(srgbRed: 0x2F / 255, green: 0x6B / 255, blue: 0xFF / 255, alpha: 1)
    ink.setFill()
    NSBezierPath(roundedRect: NSRect(x: 0, y: 0, width: 64, height: 64), xRadius: 14.4, yRadius: 14.4).fill()
    let frame = NSBezierPath(roundedRect: NSRect(x: 12, y: 17, width: 40, height: 30), xRadius: 5, yRadius: 5)
    frame.lineWidth = 3.5
    paper.setStroke()
    frame.stroke()
    blue.setFill()
    NSBezierPath(ovalIn: NSRect(x: 33, y: 23, width: 12, height: 12)).fill()
    let stem = NSBezierPath()
    stem.move(to: NSPoint(x: 39, y: 35))
    stem.line(to: NSPoint(x: 39, y: 41))
    stem.lineWidth = 3.5
    stem.lineCapStyle = .round
    blue.setStroke()
    stem.stroke()
    NSGraphicsContext.restoreGraphicsState()
    return rep.representation(using: .png, properties: [:])!
}

let root = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
let iconset = FileManager.default.temporaryDirectory.appendingPathComponent("RetakeIcon.iconset")
try? FileManager.default.removeItem(at: iconset)
try FileManager.default.createDirectory(at: iconset, withIntermediateDirectories: true)
for base in [16, 32, 128, 256, 512] {
    try render(base).write(to: iconset.appendingPathComponent("icon_\(base)x\(base).png"))
    try render(base * 2).write(to: iconset.appendingPathComponent("icon_\(base)x\(base)@2x.png"))
}
try FileManager.default.createDirectory(at: root.appendingPathComponent("Resources"), withIntermediateDirectories: true)
try render(1024).write(to: root.appendingPathComponent("Resources/icon-1024.png"))
let p = Process()
p.executableURL = URL(fileURLWithPath: "/usr/bin/iconutil")
p.arguments = ["-c", "icns", iconset.path, "-o", root.appendingPathComponent("Resources/AppIcon.icns").path]
try p.run()
p.waitUntilExit()
try? FileManager.default.removeItem(at: iconset)
print("Resources/AppIcon.icns")
