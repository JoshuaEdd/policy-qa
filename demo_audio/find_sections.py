"""Find section start times in demo_raw.mp4. Every section starts with a cleared screen that shows only
a '# ...' heading, so average brightness drops sharply there. Section 7 has one extra clear in the middle."""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
video = sys.argv[1] if len(sys.argv) > 1 else str(HERE.parent / "demo_raw.mp4")

out = subprocess.run(["ffmpeg", "-v", "info", "-i", video, "-vf", "signalstats,metadata=print:key=lavfi.signalstats.YAVG",
                      "-f", "null", "-"], capture_output=True, text=True).stderr
times = [float(t) for t in re.findall(r"pts_time:([\d.]+)", out)]
yavg = [float(v) for v in re.findall(r"YAVG=([\d.]+)", out)]
frames = list(zip(times, yavg))

drops = []
for (t0, y0), (t1, y1) in zip(frames, frames[1:]):
    if y0 - y1 > 0.3 and (not drops or t1 - drops[-1] > 2):
        drops.append(t1)
duration = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                                capture_output=True, text=True).stdout)
print(json.dumps({"duration": duration, "first_frame_yavg": frames[0][1], "drops": drops}))
