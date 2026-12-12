"""Platform Probe: what this machine and its ffmpeg can do (PRD module 3). Runs once at startup.

A missing tool is recorded as missing, never raised: the system must start on any machine.
"""
import os
import platform
import subprocess

import psutil


def _run(args) -> str:
    return subprocess.run(args, capture_output=True, text=True, timeout=10, check=True).stdout


def _try(run, args):
    try:
        return run(args)
    except (OSError, subprocess.SubprocessError, KeyError):
        return None


def _names(text, after):
    """Second column of ffmpeg's -encoders/-filters table, below the line `after`."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip().startswith(after)), 0)
    return {parts[1] for line in lines[start + 1:] if len(parts := line.split()) > 1}


def _ffmpeg(run):
    version = _try(run, ["ffmpeg", "-version"])
    if version is None:
        return None
    hwaccels = _try(run, ["ffmpeg", "-hide_banner", "-hwaccels"]) or ""
    encoders = _names(_try(run, ["ffmpeg", "-hide_banner", "-encoders"]) or "", "------")
    filters_out = _try(run, ["ffmpeg", "-hide_banner", "-filters"]) or ""
    filters = {line.split()[1] for line in filters_out.splitlines()
               if len(line.split()) > 2 and "->" in line.split()[2]}
    return {"version": version.split()[2] if version.startswith("ffmpeg version") else version.split("\n")[0],
            "hwaccels": [line.strip() for line in hwaccels.splitlines()[1:] if line.strip()],
            "mjpeg_encoder": "mjpeg" in encoders,
            "filters": {name: name in filters for name in ("scale", "fps", "drawtext")}}


def _gpu(run, exists):
    devices = ["/dev/dri"] if exists("/dev/dri") else []
    nvidia = _try(run, ["nvidia-smi", "-L"])
    devices += [line for line in (nvidia or "").splitlines() if line.strip()]
    reason = ("no GPU meter implemented yet (phase 1 decodes on CPU)" if devices
              else "no GPU visible to this process (no /dev/dri, no nvidia-smi)")
    return {"devices": devices, "meter": "none", "reason": reason}


def probe(run=_run, exists=os.path.exists) -> dict:
    return {
        "os": platform.system(),
        "arch": platform.machine(),
        "in_container": exists("/.dockerenv") or exists("/run/.containerenv"),
        "cpu_count": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count(),
        "memory_bytes": psutil.virtual_memory().total,
        "ffmpeg": _ffmpeg(run),
        "gpu": _gpu(run, exists),
    }
