#!/bin/bash
# Builds mac/Retake.app: the Swift window + a copy of the Python engine (../retake).
#
#   ./build.sh                                     local build, ad-hoc signature
#   SIGN_ID="Developer ID Application" ./build.sh  distribution signature with Hardened Runtime (used by release.sh)
set -euo pipefail
cd "$(dirname "$0")"

VERSION=$(python3 -c "import re;print(re.search(r\"__version__ = '([^']+)'\", open('../retake/__init__.py').read())[1])")
IFS=. read -r MA MI PA <<<"$VERSION"
BUILD=$((MA * 10000 + MI * 100 + PA))   # 0.2.0 -> 200: always grows with the version

swift build -c release --arch arm64 --arch x86_64 >/dev/null
BIN_DIR="$(swift build -c release --arch arm64 --arch x86_64 --show-bin-path)"

APP="Retake.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/engine"
cp "$BIN_DIR/Retake" "$APP/Contents/MacOS/Retake"
cp Resources/AppIcon.icns "$APP/Contents/Resources/AppIcon.icns"
# the engine: Python sources and the web page only (no caches)
rsync -a --exclude '__pycache__' --exclude '*.pyc' --exclude '.DS_Store' ../retake "$APP/Contents/Resources/engine/"
cp ../LICENSE "$APP/Contents/Resources/LICENSE"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Retake</string>
  <key>CFBundleDisplayName</key><string>Retake</string>
  <key>CFBundleIdentifier</key><string>io.github.rafabittt.retake</string>
  <key>CFBundleExecutable</key><string>Retake</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>${VERSION}</string>
  <key>CFBundleVersion</key><string>${BUILD}</string>
  <key>CFBundleDevelopmentRegion</key><string>en</string>
  <key>CFBundleLocalizations</key><array><string>en</string><string>pt-BR</string></array>
  <key>CFBundleAllowMixedLocalizations</key><true/>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.video</string>
  <key>NSHumanReadableCopyright</key><string>© 2026 Marcai Tecnologia Ltda · MIT · by rafabittt</string>
  <key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict>
</plist>
PLIST

if [[ -n "${SIGN_ID:-}" ]]; then
  codesign --force --options runtime --timestamp --sign "$SIGN_ID" "$APP"
  codesign --verify --deep --strict "$APP"
else
  codesign --force --sign - "$APP" >/dev/null
fi
echo "Built: $(pwd)/$APP ($VERSION, build $BUILD)"
