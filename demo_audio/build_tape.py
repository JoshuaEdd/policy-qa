"""Write demo.tape so each section stays on screen at least as long as its narration clip.
Waiting for the server and the model is hidden (not recorded), so visible time per section is
typing time + Sleeps, which makes section start times predictable for the audio merge."""
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TYPING = 0.04          # seconds per character (Set TypingSpeed 40ms)
PAD = 1.0              # extra seconds on screen after each clip ends
SCALE = 1.12           # VHS drops frames on this machine, so recorded sleeps come out shorter; compensate


def clip_len(i):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(HERE / f"clip{i}.mp3")], capture_output=True, text=True).stdout
    return float(out)


def q(s):
    assert "`" not in s
    return "`" + s + "`"


CURL = 'curl -s -X POST localhost:8000/ask -H "Content-Type: application/json" -d \'{"question": "%s"}\' | python -m json.tool'
RESULTS = ("python -c \"import csv; [print(r['id'].rjust(2), r['outcome'].ljust(16), r['citations']) "
           "for r in csv.DictReader(open('results.csv', encoding='utf-8'))]\"")

# each section: heading, then a list of steps: ("run", cmd) typed visibly and executed with output waited for
# hidden; ("clear", heading) clears the screen and prints a heading instantly.
SECTIONS = [
    ("# Start the server (loads 10 policies, builds the BM25 + embedding index)",
     [("start", "python -m app > server.log 2>&1 &"), ("run", "tail -n 5 server.log")]),
    ("# Step 1: health check", [("run", "curl -s localhost:8000/health | python -m json.tool")]),
    ("# Step 2: simple question", [("run", CURL % "How much paternity leave do I get?")]),
    ("# Step 3: multi-document question (two citations)",
     [("run", CURL % "I stayed in a hotel costing NGN 70,000 per night on a domestic work trip. "
                     "Is that within the limit, and who needs to approve my claim?")]),
    ("# Step 4: not covered by the policies (refusal)",
     [("run", CURL % "Can I bring my dog to the office?")]),
    ("# Step 5: empty question returns HTTP 422",
     [("run", 'curl -s -i -X POST localhost:8000/ask -H "Content-Type: application/json" -d \'{"question": ""}\'; echo')]),
    ("# Tests (recorded earlier: the suite takes about 5 minutes) and evaluation results",
     [("run", "cat pytest_output.txt"), ("clear", "# Final evaluation: results.csv"), ("run", RESULTS),
      ("run", "kill %1")]),
]


def main():
    lines = [
        "Output demo_raw.mp4",
        'Set Shell "bash"',
        "Set Width 1280",
        "Set Height 720",
        "Set FontSize 18",
        'Set Theme "Dracula"',
        "Set TypingSpeed 40ms",
        "Set Framerate 15",
        "Set Padding 24",
        "",
        "Hide",
        q("cd '%s' && source .venv/Scripts/activate && export PYTHONIOENCODING=utf-8 && rm -f server.log && PS1='(.venv) $ ' && clear" % ROOT.as_posix()),
    ]
    lines[-1] = "Type " + lines[-1]
    lines += ["Enter", "Wait /\\$$/"]

    timeline, t = [], 0.0
    for i, (heading, steps) in enumerate(SECTIONS, 1):
        target = (clip_len(i) + PAD) * SCALE
        timeline.append({"section": i, "start": round(t, 2), "clip": round(clip_len(i), 2)})
        lines += ["", f"# ---- section {i}: visible {target:.2f}s ----",
                  "Hide", "Type " + q(f"clear; echo '{heading}'; echo"), "Enter", "Wait /\\$$/", "Show"]
        typed = 0.0
        for kind, cmd in steps:
            if kind == "clear":
                lines += ["Hide", "Type " + q(f"clear; echo '{cmd}'; echo"), "Enter", "Wait /\\$$/", "Show"]
                continue
            lines += ["Type " + q(cmd), "Sleep 500ms", "Hide", "Enter"]
            typed += len(cmd) * TYPING + 0.5
            if kind == "start":       # wait (hidden) until the index is built and /health answers
                lines += ["Type " + q("until curl -sf localhost:8000/health >/dev/null; do sleep 2; done"),
                          "Enter", "Wait@600s /\\$$/"]
            else:
                lines += ["Wait@180s /\\$$/"]
            lines += ["Show"]
            if kind == "run" and len(steps) > 1:
                lines += ["Sleep 6s" if cmd != steps[-1][1] else "Sleep 0s"]
                typed += 6 if cmd != steps[-1][1] else 0
        rest = max(target - typed, 1.0)
        lines += [f"Sleep {rest * 1000:.0f}ms"]
        t += typed + rest

    (ROOT / "demo.tape").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (HERE / "timeline.json").write_text(json.dumps(timeline, indent=1))
    print(json.dumps(timeline), f"total {t:.1f}s")


if __name__ == "__main__":
    main()
