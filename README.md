# Retake

**Frame-accurate video review between people and AI agents.**

[Português](README.pt-BR.md)

Your client opens one link (on a phone too), types their name, pauses the video, taps the spot or draws on the frame, and writes what should change. No account, no install.

The note lands on your disk as plain JSON, with a picture of the exact frame and the drawing. Your editing agent (Claude Code or any other) reads it, fixes the video, publishes the next version and answers the note. The client sees the new version in the same link, compares it with the previous one by dragging a line, and approves the fix or says it is still there.

```
client  ──marks frame 126──▶  review/reel.json + note_3.jpg  ──▶  agent edits
   ▲                                                                   │
   └──── "fixed in v3: logo 30% bigger"  ◀── reel_v3.mp4 + reply ◀─────┘
```

## Why

Video feedback in words is slow and vague ("the thing near the start, on the left"). Agents that edit video need the opposite: an exact frame, an exact spot, and a file they can read. Retake gives both sides what they need.

## What it does

- **One link per client or project**, not per video. Every video in the project folder shows up; new files appear by themselves.
- **Versions by file name.** `reel_v1.mp4`, `reel_v2.mp4` (or `Reel v3.mov`) become versions 1 and 2 of "reel". The newest opens first; the previous one is one tap away for a before/after comparison with a draggable divider.
- **Pin, pen, arrow, box, circle** on the frame, plus a time range. Frame-by-frame stepping, slow motion, loop, audio waveform, keyboard shortcuts.
- **Note lifecycle:** open → fixed (with the agent's reply and the version that has the fix) → approved, or still there.
- **Agent-first:** notes are JSON next to the video, with a `_readme` that explains every field. Plus a CLI and an MCP server.
- **Light copies:** big files or codecs browsers cannot play (ProRes...) get a 720p H.264 copy for review, with the same frame rate, so frame numbers stay exact.
- **English and Portuguese**, light and dark, phone and desktop.
- **No dependencies.** Python 3.9+ standard library and one HTML page. `ffmpeg` for thumbnails and light copies; `cloudflared` for the outside link.

## Quick start (macOS)

```bash
brew install ffmpeg cloudflared        # if you don't have them
git clone https://github.com/<owner>/retake && cd retake
bin/retake new "Acme launch" ~/Videos/acme     # a project = a folder of videos
bin/retake start --share                       # server + outside link
bin/retake link acme-launch                    # send this link to the client
```

Open `http://localhost:8780/` to see your projects, turn the outside link on or off and copy links.

To try it without real footage: `scripts/make-demo.sh && bin/retake new "Demo" demo`.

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

```bash
claude mcp add retake -- /path/to/retake/bin/retake mcp
```

Tools: `list_projects`, `list_notes`, `get_note` (returns the frame picture as an image), `reply_note`, `set_note_status`, `publish_version`, `get_link`. Agents can mark notes fixed; only people approve.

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

- Each project link has a long random secret. Anyone with the link can view that project and write notes, so share it like a private document. `retake newlink <project>` replaces it.
- Guests see only that project's videos and notes. They can delete only their own notes. Your project list, settings and the rest of your disk are only reachable from this computer.
- The server listens on `127.0.0.1` only. Requests that come through the tunnel are never treated as the owner.

## Commands

| Command | What it does |
|---|---|
| `retake new "<title>" <folder>` | Make a project from a folder of videos |
| `retake start [--share]` / `retake stop` | Run the server in the background / stop everything |
| `retake share` / `retake unshare` | Turn the outside link on / off |
| `retake link <project>` / `retake newlink <project>` | Show the client link / replace it with a new secret |
| `retake projects` / `retake videos <project>` | List projects / videos and versions |
| `retake notes <project> [--video V] [--status S] [--json]` | Read notes (`todo`, `open`, `fixed`, `approved`, `still_there`, `all`) |
| `retake reply <project> <video> <id> "<text>" [--fixed] [--version N]` | Answer a note |
| `retake publish <file> --project P [--video V] [--move]` | Add a file as the next version |
| `retake mcp` | MCP server on stdio |
| `retake service install` / `uninstall` | Start with your Mac (launchd) |

## Development

```bash
python3 -m unittest discover -s tests
```

The whole app is `retake/` (Python) and `retake/web/` (one page, no build step). The interface follows the Grafite design system (`retake/web/grafite.css`).

## License

MIT © 2026 Marcai Tecnologia Ltda. See [LICENSE](LICENSE).
