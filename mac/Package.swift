// swift-tools-version:5.9
import PackageDescription

// Retake for Mac: a small window around the Retake dashboard.
// The review engine is the Python package in ../retake (copied into the app by build.sh).
let package = Package(
    name: "Retake",
    platforms: [.macOS(.v13)],
    targets: [
        .executableTarget(
            name: "Retake",
            path: "Sources/Retake",
            linkerSettings: [.linkedFramework("AppKit"), .linkedFramework("WebKit")]
        )
    ]
)
