// Makes Resources/AppIcon.icns from the same drawing as retake/web/icon.svg (speech bubble + blue play).
// Run from the mac/ folder: swift make-icon.swift
import AppKit

func render(_ px: Int) -> Data {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: px, pixelsHigh: px, bitsPerSample: 8, samplesPerPixel: 4,
                               hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    let s = CGFloat(px) / 1024
    // macOS icon grid: an 824 px body with a 100 px margin; the SVG is 100 units, y pointing down
    let t = NSAffineTransform()
    t.translateX(by: 100 * s, yBy: 924 * s)
    t.scaleX(by: 824 * s / 100, yBy: -824 * s / 100)
    t.concat()
    let paper = NSColor(srgbRed: 0xF2 / 255, green: 0xF2 / 255, blue: 0xF5 / 255, alpha: 1)
    let ink = NSColor(srgbRed: 0x1D / 255, green: 0x1D / 255, blue: 0x1F / 255, alpha: 1)
    let blue = NSColor(srgbRed: 0x2F / 255, green: 0x6B / 255, blue: 0xFF / 255, alpha: 1)
    paper.setFill()
    NSBezierPath(roundedRect: NSRect(x: 0, y: 0, width: 100, height: 100), xRadius: 22.5, yRadius: 22.5).fill()
    // speech bubble: rounded body plus a tail at the bottom left
    ink.setFill()
    NSBezierPath(roundedRect: NSRect(x: 16, y: 20, width: 68, height: 50), xRadius: 14, yRadius: 14).fill()
    let tail = NSBezierPath()
    tail.move(to: NSPoint(x: 30, y: 60))
    tail.line(to: NSPoint(x: 44, y: 70))
    tail.line(to: NSPoint(x: 30, y: 81))
    tail.close()
    tail.fill()
    // play button in the one accent color
    let play = NSBezierPath()
    play.move(to: NSPoint(x: 44, y: 33))
    play.line(to: NSPoint(x: 44, y: 57))
    play.line(to: NSPoint(x: 63, y: 45))
    play.close()
    play.lineWidth = 3
    play.lineJoinStyle = .round
    blue.setFill()
    blue.setStroke()
    play.fill()
    play.stroke()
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
