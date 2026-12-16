// swift-tools-version:5.9
import PackageDescription

// Retake for Mac: a small window around the Retake dashboard.
// The review engine is the Python package in ../retake (copied into the app by build.sh).
let package = Package(
    name: "Retake",
    platforms: [.macOS(.v13)],
    dependencies: [
        // Sparkle: automatic updates outside the App Store (same setup as TecTec and Legroom)
        .package(url: "https://github.com/sparkle-project/Sparkle", from: "2.11.0"),
    ],
    targets: [
        .executableTarget(
            name: "Retake",
            dependencies: [.product(name: "Sparkle", package: "Sparkle")],
            path: "Sources/Retake",
            linkerSettings: [
                .linkedFramework("AppKit"),
                .linkedFramework("WebKit"),
                // Sparkle.framework lives in Retake.app/Contents/Frameworks
                .unsafeFlags(["-Xlinker", "-rpath", "-Xlinker", "@executable_path/../Frameworks"]),
            ]
        )
    ]
)
