#!/bin/zsh
# Makes a notarized dist/Retake.dmg (stable name, so releases/latest/download/Retake.dmg always works) for a GitHub release:
#   build with Developer ID (Hardened Runtime) -> DMG -> notarization -> staple -> Gatekeeper check.
#
# Needs (once): a "Developer ID Application" certificate in the Keychain and notarization credentials:
#   xcrun notarytool store-credentials <profile> --apple-id <id> --team-id <team> --password <app password>
# Profile: NOTARY_PROFILE (default legroom-notary).
set -euo pipefail
cd "$(dirname "$0")"

PROFILE=${NOTARY_PROFILE:-legroom-notary}
if ! security find-identity -v -p codesigning | grep -q "Developer ID Application"; then
  echo "No 'Developer ID Application' certificate in the Keychain." >&2
  exit 1
fi

SIGN_ID="Developer ID Application" ./build.sh
VERSION=$(/usr/libexec/PlistBuddy -c "Print CFBundleShortVersionString" Retake.app/Contents/Info.plist)
mkdir -p dist
DMG=dist/Retake.dmg
rm -f "$DMG"

echo "▸ DMG"
STAGE=dist/stage.noindex; rm -rf "$STAGE"; mkdir -p "$STAGE"
cp -R Retake.app "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "Retake" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null
rm -rf "$STAGE"
codesign --sign "Developer ID Application" --timestamp "$DMG"

echo "▸ notarization (a few minutes)"
xcrun notarytool submit "$DMG" --keychain-profile "$PROFILE" --wait
xcrun stapler staple "$DMG"
xcrun stapler validate "$DMG"
spctl --assess --type open --context context:primary-signature --verbose=2 "$DMG"

# back to an ad-hoc local build
./build.sh >/dev/null
echo "✓ $DMG"
