#!/usr/bin/env python3
"""Adds a version to appcast.xml (Sparkle's update feed, at the root of the repository).

Usage:
    mac/appcast.py <dmg> <version> <build> [--notes <file.html>]

Signs the DMG with Sparkle's `sign_update` (the EdDSA key stays in the Keychain, account
"tectec", shared by rafabittt's apps; the tool reads it itself) and puts a new <item> at the
top of the feed. The download URL is the DMG attached to the GitHub release `v<version>`:
publish the release with the same file before pushing the appcast.
"""
import glob
import html
import os
import re
import subprocess
import sys
from email.utils import formatdate

REPO = "rafabittt/retake"
ACCOUNT = "tectec"
MIN_SYSTEM = "13.0"
MAC = os.path.dirname(os.path.abspath(__file__))
FEED = os.path.join(os.path.dirname(MAC), "appcast.xml")

EMPTY = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle">
  <channel>
    <title>Retake</title>
    <link>https://github.com/{repo}</link>
    <description>Retake updates</description>
    <language>en</language>
  </channel>
</rss>
"""


def find_sign_update():
    hits = sorted(glob.glob(os.path.join(MAC, ".build/artifacts/sparkle/Sparkle/bin/sign_update")))
    if hits:
        return hits[-1]
    sys.exit("sign_update not found. Run mac/build.sh once so Swift Package Manager downloads Sparkle.")


def main():
    args = sys.argv[1:]
    notes = None
    if "--notes" in args:
        i = args.index("--notes")
        with open(args[i + 1]) as f:
            notes = f.read()
        del args[i:i + 2]
    dmg, version, build = args
    out = subprocess.run([find_sign_update(), "--account", ACCOUNT, dmg],
                         check=True, capture_output=True, text=True).stdout.strip()
    sig = re.search(r'sparkle:edSignature="([^"]+)"', out).group(1)
    length = re.search(r'length="(\d+)"', out).group(1)
    url = f"https://github.com/{REPO}/releases/download/v{version}/{os.path.basename(dmg)}"
    release_page = f"https://github.com/{REPO}/releases/tag/v{version}"
    description = notes if notes else f'<p><a href="{release_page}">What\'s new in Retake {version}</a></p>'

    item = f"""    <item>
      <title>Retake {html.escape(version)}</title>
      <pubDate>{formatdate(usegmt=True)}</pubDate>
      <sparkle:version>{html.escape(build)}</sparkle:version>
      <sparkle:shortVersionString>{html.escape(version)}</sparkle:shortVersionString>
      <sparkle:minimumSystemVersion>{MIN_SYSTEM}</sparkle:minimumSystemVersion>
      <sparkle:fullReleaseNotesLink>{release_page}</sparkle:fullReleaseNotesLink>
      <description><![CDATA[{description}]]></description>
      <enclosure url="{url}" length="{length}" type="application/octet-stream" sparkle:edSignature="{sig}"/>
    </item>
"""
    if os.path.exists(FEED):
        with open(FEED) as f:
            feed = f.read()
    else:
        feed = EMPTY.format(repo=REPO)
    # replaces an entry with the same build (running the release again)
    feed = re.sub(r"    <item>\n(?:(?!</item>).)*?<sparkle:version>" + re.escape(build) + r"</sparkle:version>.*?</item>\n",
                  "", feed, flags=re.S)
    feed = feed.replace("    <item>", item + "    <item>", 1) if "<item>" in feed else \
        feed.replace("  </channel>", item + "  </channel>", 1)
    with open(FEED, "w") as f:
        f.write(feed)
    print(f"appcast.xml: Retake {version} ({build}) -> {url}")


if __name__ == "__main__":
    main()
