# Retake

**Free, open-source, self-hosted video review tool. Your client marks the exact frame, you or your AI agent fix it.**

Website: https://rafabitt.com.br/retake/

[Português](https://github.com/rafabittt/retake/blob/main/README.pt-BR.md)

<p align="center">
  <img src="https://raw.githubusercontent.com/rafabittt/retake/main/docs/review-desktop.png" alt="Retake review page: a note pinned on the frame, with the agent reply and Approve / Still there" width="74%">
  <img src="https://raw.githubusercontent.com/rafabittt/retake/main/docs/review-mobile-en.png" alt="Retake on a phone, dark mode" width="22%">
</p>

Your client opens one link (on a phone too), pauses the video, taps the spot or draws on the frame, and writes what should change. They type a name only when sending the first note. No account, no install.

The note lands on your disk as plain JSON, with a picture of the exact frame and the drawing. Your editing agent (Claude Code or any other) reads it, fixes the video, publishes the next version and answers the note. The client sees the new version in the same link, compares it with the previous one by dragging a line, and approves the fix or says it is still there.

```
client  ──marks frame 126──▶  review/reel.json + note_3.jpg  ──▶  agent edits
   ▲                                                                   │
   └──── "fixed in v3: logo 30% bigger"  ◀── reel_v3.mp4 + reply ◀─────┘
```

## Why

Video feedback in words is slow and vague ("the thing near the start, on the left"). Agents that edit video need the opposite: an exact frame, an exact spot, and a file they can read. Retake gives both sides what they need.

## Is it a Frame.io alternative?

For getting notes and approvals from clients, yes: comments and drawings on the exact frame, version comparison and approval of each fix, free. It is not a cloud service: there is no online storage and no team accounts, and your computer has to be on for the link to open. Retake is not affiliated with Frame.io or Adobe.

## What it does

- **One link per client or project**, not per video. Every video in the project folder shows up; new files appear by themselves.
- **Versions by file name.** `reel_v1.mp4`, `reel_v2.mp4` (or `Reel v3.mov`) become versions 1 and 2 of "reel". The newest opens first; the previous one is one tap away for a before/after comparison with a draggable divider.
- **Pin, pen, arrow, box, circle** on the frame, plus a time range. Frame-by-frame stepping, slow motion, loop, audio waveform, keyboard shortcuts.
- **Note lifecycle:** open → fixed (with the agent's reply and the version that has the fix) → approved, or still there.
- **Agent-first:** notes are JSON next to the video, with a `_readme` that explains every field. Plus a CLI and an MCP server.
- **Light copies:** big files or codecs browsers cannot play (ProRes...) get a 720p H.264 copy for review, with the same frame rate, so frame numbers stay exact.
- **English and Portuguese**, light and dark, phone and desktop.
- **Light to install.** Python 3.9+ standard library and one HTML page, nothing else from pip. `ffmpeg` for thumbnails and light copies; `cloudflared` for the outside link.

![Comparing two versions with a draggable divider](https://raw.githubusercontent.com/rafabittt/retake/main/docs/compare-desktop.png)

## Requirements

- **Python 3.9 or newer.** Nothing else from pip.
- **ffmpeg** (recommended) for thumbnails, waveforms and light copies. Without it, videos still play but browsers may not open ProRes or very large files.
- **cloudflared** for the outside link. Not needed if you only review on your own network or bring your own tunnel.
- macOS or Linux. `retake service` (start at login) is macOS only. On Linux, use systemd or any process manager to run `retake serve --share`.

## Mac app

[Download Retake.dmg](https://github.com/rafabittt/retake/releases/latest/download/Retake.dmg), drag Retake to Applications and open it. Your dashboard opens in its own window, already signed in as the owner, and Retake lives in Launchpad and the Dock like any other app.

- It runs the same Retake that is in this repository (bundled inside the app), so everything below still applies.
- If a Retake server is already running (for example from `retake service`), the app just connects to it.
- Closing the window or quitting the app does not stop the server, so client links keep working. `retake stop` stops it.
- Needs macOS 13 or newer and Python 3.9+. If Python is missing, the app offers to install Apple's free command line tools. For thumbnails and the outside link, also `brew install ffmpeg cloudflared`.
- **Connect Claude** (Retake menu, or the card at the bottom of the dashboard) adds Retake to Claude Code and the Claude app in one click, using the copy inside the app. Then just ask Claude: "make a review link with the videos in ~/Renders/Acme".
- For the `retake` command in Terminal, install the CLI too (below).

## Quick start

```bash
brew install ffmpeg cloudflared        # macOS; on Linux use your package manager
pipx install retake-review
retake new "Acme launch" ~/Videos/acme     # a project = a folder of videos
retake start --share                       # server + outside link
retake open                                # your dashboard, in your browser
retake link acme-launch                    # send this link to the client
```

Retake is on [PyPI](https://pypi.org/project/retake-review/) as `retake-review` (`pip install retake-review` works too); the command is `retake`.

No pipx? `git clone https://github.com/rafabittt/retake && cd retake` and use `bin/retake` instead of `retake`.

`retake open` signs your browser in as the owner and opens the dashboard, where you see your projects, turn the outside link on or off and copy links. Do it once per browser.

To try it without real footage: `scripts/make-demo.sh && retake new "Demo" demo`.

## For human editors

You do not need an AI agent. If you edit in CapCut, Premiere, Final Cut or anything else:

1. Make a project for the folder you export to, and send the client link.
2. Export the cut into that folder as `name_v1.mp4` (long videos are fine; big files get a light copy for review).
3. Open the project in Retake. Each note shows the time, the frame and the drawing; click it to jump there.
4. Fix it in your editor, export `name_v2.mp4` into the same folder, and press **Mark fixed** on each note (you can also reply).
5. The client sees v2 in the same link, compares it with v1 and approves each fix, or says it is still there.

## For agents

Notes live in `<project folder>/review/<video>.json`:

```json
{
 "_readme": "Retake review notes. One file per video, covering all its versions. ...",
 "video": "reel",
 "versions": [{"v": 1, "file": "reel_v1.mp4", "fps": 29.97}, {"v": 2, "file": "reel_v2.mp4", "fps": 29.97}],
 "notes": [{
   "id": 3, "version": 2, "t": 4.204, "t2": null, "frame": 126, "frame2": null,
   "text": "The logo is too small here", "author": "Ana",
   "pin": [0.72, 0.18], "drawing": [{"type": "box", "color": "#FF4D3A", "a": [0.6, 0.1], "b": [0.85, 0.27]}],
   "status": "open", "fixed_in": null, "replies": [], "image": "review/reel/note_3.jpg"
 }]
}
```

Coordinates go from 0 to 1 inside the video frame (0,0 = top left). `image` is the frame with the drawing on it.

### CLI

```bash
retake notes acme-launch                     # what is still to do (add --json for machines)
retake reply acme-launch reel 3 "Logo is 30% bigger now" --fixed --as Claude
retake publish ~/renders/reel.mp4 --project acme-launch --video reel   # becomes reel_v3.mp4
retake status acme-launch reel 3 open
```

### MCP server

Your agent runs Retake without touching its window: it creates projects, makes client links (turning on the outside link by itself) and works through the notes.

```bash
claude mcp add --scope user retake -- retake mcp
```

From a clone instead of pipx: `claude mcp add --scope user retake -- /path/to/retake/bin/retake mcp`. With the Mac app, use **Retake › Connect Claude…** instead (it also sets up the Claude app).

Tools:

| Tool | What it does |
| --- | --- |
| `create_project` | Makes a project from a folder of videos (optionally copies or moves files in) and returns the client link |
| `get_link` | Client link of a project; turns the outside link on if needed |
| `new_link` | Replaces a leaked link (the old one stops working) |
| `sharing_status` | Is the server up, is the outside link on, which address |
| `list_projects` | Projects with open notes and their links |
| `list_notes`, `get_note` | Notes to do; `get_note` returns the frame picture as an image |
| `reply_note`, `set_note_status` | Answer a note, mark it fixed |
| `publish_version` | Adds a new render as the next version |

Agents can mark notes fixed; only people approve.

## Hosting

Retake runs on your computer and the outside link is a free [Cloudflare quick tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/) (no account). Two things to know:

- **The computer has to be on** for the link to open. While the tunnel runs, Retake keeps the Mac from sleeping on its own (closing the lid still sleeps it). `retake service install` starts Retake when you log in.
- **The quick tunnel address changes** when it restarts. For a fixed address, run your own tunnel (a Cloudflare named tunnel on your domain, or Tailscale Funnel) to `http://127.0.0.1:8780` and put it in `~/.retake/config.json`:

  ```json
  {"public_url": "https://review.example.com"}
  ```

  Client links (`/p/<secret>/`) keep working across restarts because the secret part never changes.

A hosted, always-on mode is on the roadmap.

## Security

**Client links**
- Each project link has a long random secret (24 characters). Anyone with the link can view that project and write notes, so share it like a private document.
- Links do not expire. `retake newlink <project>` replaces the secret and the old link stops working at once.
- Guests see only that project's videos and notes. Your project list, settings and the rest of your disk are never reachable through a client link.

**Owner access**
- The server listens on `127.0.0.1` only. The dashboard and owner API need two things: a request from this computer (not through the tunnel or a proxy) and an owner cookie.
- The cookie comes from `retake open`, which reads a random key from `~/.retake/owner.key` (file mode 600). Other users or web pages on the same computer cannot act as the owner without that key.
- If you put your own reverse proxy in front of Retake, make it send `X-Forwarded-For` or `Forwarded`, so outside requests are never mistaken for local ones.

**Limits**
- Notes per guest: 30 per minute per visitor and 120 per minute per link. Over that, the page asks them to wait.
- 500 notes per video, 200 replies per note, 3 MB per frame image and 500 MB of images per project. Over the image quota, the note is kept without the picture.

**Deleting**
- Guests can delete only notes they wrote in the same browser (a random id kept in that browser; only its hash is saved). The owner can delete any note.
- Deleted notes are never lost: they move to `review/_deleted/<video>.jsonl`, with their frame image.

**What is checked**
- Everything a guest writes is shown as text, never as HTML. Pages send a strict Content Security Policy with a one-time nonce for scripts.
- File paths are resolved and must stay inside the project folder; links (symlinks) that point outside it are not served.
- Drawings are checked shape by shape (coordinates clamped to the frame) and frame images must be real JPEG files.

## Commands

| Command | What it does |
|---|---|
| `retake new "<title>" <folder>` | Make a project from a folder of videos |
| `retake start [--share]` / `retake stop` | Run the server in the background / stop everything |
| `retake open` | Open the dashboard in your browser, signed in as the owner |
| `retake share` / `retake unshare` | Turn the outside link on / off |
| `retake link <project>` / `retake newlink <project>` | Show the client link / replace it with a new secret |
| `retake projects` / `retake videos <project>` | List projects / videos and versions |
| `retake notes <project> [--video V] [--status S] [--json]` | Read notes (`todo`, `open`, `fixed`, `approved`, `still_there`, `all`) |
| `retake reply <project> <video> <id> "<text>" [--fixed] [--version N]` | Answer a note |
| `retake publish <file> --project P [--video V] [--move]` | Add a file as the next version |
| `retake mcp` | MCP server on stdio |
| `retake service install` / `uninstall` | Start with your Mac (launchd, macOS only) |

## Development

```bash
python3 -m unittest discover -s tests
```

The whole app is `retake/` (Python) and `retake/web/` (one page, no build step). The interface follows the Grafite design system (`retake/web/grafite.css`).

The Mac app is `mac/`: a small Swift window (AppKit + WebKit, no dependencies) that bundles `retake/`, runs `python3 -m retake open --print-url` and shows the dashboard. `mac/build.sh` builds `mac/Retake.app`; `mac/release.sh` makes the notarized DMG.

## More free apps

Other free, open-source Mac apps by the same author: [rafabitt.com.br](https://rafabitt.com.br/).

## License

Made by [Rafael Bittencourt (@rafabittt)](https://github.com/rafabittt). MIT © 2026 Marcai Tecnologia Ltda. See [LICENSE](https://github.com/rafabittt/retake/blob/main/LICENSE).
