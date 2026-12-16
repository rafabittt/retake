#!/bin/zsh
# Makes a notarized dist/Retake.dmg (stable name, so releases/latest/download/Retake.dmg always works) for a GitHub release:
#   build with Developer ID (Hardened Runtime) -> DMG -> notarization -> staple -> Gatekeeper check -> appcast.xml.
#
# Needs (once): a "Developer ID Application" certificate in the Keychain and notarization credentials:
#   xcrun notarytool store-credentials <profile> --apple-id <id> --team-id <team> --password <app password>
# Profile: NOTARY_PROFILE (default legroom-notary).
# Sparkle's update key in the Keychain, account "tectec" (shared by rafabittt's apps; sign_update reads it itself).
#
# Releasing a version:
#   1. Bump __version__ in retake/__init__.py and pyproject.toml (the build number comes from it and always grows).
#   2. Optional: write the notes in dist/notes-<version>.html (shown in the update window).
#   3. mac/release.sh  -> notarized dist/Retake.dmg + a new item at the top of ../appcast.xml
#   4. gh release create v<version> mac/dist/Retake.dmg, then commit and push appcast.xml
#      (the app reads it from the main branch, so people get the update only after the push).
set -euo pipefail
cd "$(dirname "$0")"

PROFILE=${NOTARY_PROFILE:-legroom-notary}
if ! security find-identity -v -p codesigning | grep -q "Developer ID Application"; then
  echo "No 'Developer ID Application' certificate in the Keychain." >&2
  exit 1
fi

SIGN_ID="Developer ID Application" ./build.sh
VERSION=$(/usr/libexec/PlistBuddy -c "Print CFBundleShortVersionString" Retake.app/Contents/Info.plist)
BUILD=$(/usr/libexec/PlistBuddy -c "Print CFBundleVersion" Retake.app/Contents/Info.plist)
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

echo "▸ appcast (Sparkle's update feed)"
NOTES=dist/notes-$VERSION.html
if [[ -f $NOTES ]]; then python3 appcast.py "$DMG" "$VERSION" "$BUILD" --notes "$NOTES"
else python3 appcast.py "$DMG" "$VERSION" "$BUILD"; fi

# back to an ad-hoc local build
./build.sh >/dev/null
echo "✓ $DMG ($VERSION, build $BUILD)"
echo "  next: gh release create v$VERSION $DMG, then commit and push appcast.xml"
