"""Extract the '>' narration lines from DEMO.md (one clip per timed section) and synthesise them with edge-tts."""
import asyncio
import re
import subprocess
import sys
from pathlib import Path

import edge_tts

HERE = Path(__file__).resolve().parent
DEMO = HERE.parent / "DEMO.md"
VOICE = "en-GB-RyanNeural"


def sections():
    out, title = [], None
    for line in DEMO.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\*\*(\d+:\d+) – (.+?)\*\*", line)
        if m:
            title = m.group(0)
            out.append({"title": title, "lines": []})
        elif line.startswith(">") and out:
            out[-1]["lines"].append(line.lstrip("> ").strip())
    return [s for s in out if s["lines"]]


def speakable(text: str) -> str:
    # remove markdown/code punctuation only; words and figures are unchanged
    text = text.replace('`{"status": "ok"}`', "status OK")
    text = text.replace("`", "")
    text = text.replace("GET /health", "GET slash health")
    text = text.replace("bge-small", "B G E small")
    return text


async def main():
    for i, s in enumerate(sections(), 1):
        text = speakable(" ".join(s["lines"]))
        (HERE / f"clip{i}.txt").write_text(f"{s['title']}\n{text}\n", encoding="utf-8")
        await edge_tts.Communicate(text, VOICE).save(str(HERE / f"clip{i}.mp3"))
        dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                              str(HERE / f"clip{i}.mp3")], capture_output=True, text=True).stdout.strip()
        print(f"clip{i}  {float(dur):6.2f}s  {s['title']}")


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
