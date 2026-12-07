"""Runs inside the publisher container: reads an RTSP path with the ADR 0002 ffmpeg command
(decode -> fps -> scale -> MJPEG on stdout) and prints JSON stats about JPEG arrival times."""
import json
import subprocess
import sys
import time

url, seconds, fps = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
cmd = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-rtsp_transport", "tcp", "-fflags", "nobuffer",
       "-i", url, "-vf", f"fps={fps},scale=640:360", "-c:v", "mjpeg", "-q:v", "5", "-f", "image2pipe", "-"]
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
arrivals, buf, start = [], b"", time.monotonic()
while time.monotonic() - start < seconds:
    chunk = p.stdout.read1(65536)
    if not chunk:
        break
    buf += chunk
    while (end := buf.find(b"\xff\xd9")) != -1:  # one JPEG ends at each EOI marker
        arrivals.append(time.monotonic() - start)
        buf = buf[end + 2:]
p.kill()
warnings = p.stderr.read().decode(errors="replace").strip().splitlines()
gaps = [b - a for a, b in zip(arrivals, arrivals[1:])]
print(json.dumps({"frames": len(arrivals), "first": arrivals[0] if arrivals else None,
                  "max_gap": max(gaps) if gaps else None, "warnings": warnings[-20:]}))
