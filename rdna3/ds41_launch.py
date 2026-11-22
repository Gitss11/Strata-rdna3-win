#!/usr/bin/env python3
"""Start one of the two prepared DeepSeek-V4.1-Flash modes (the configs ds41_prepare.py writes)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys

import psutil

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "rdna3" / "configs"


def say(line: str = "") -> None:
    print(line, flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["gpu", "cpu"], required=True)
    ap.add_argument("--port", type=int, default=47841)
    ap.add_argument("--check", action="store_true", help="validate the files and the port, start nothing")
    a = ap.parse_args()
    path = CFG / f"dsv41-{a.mode}.json"
    if not path.is_file():
        say("DeepSeek is not prepared yet.")
        say("Put the model shards and shared files in place, then double-click PREPARE-DS41.bat.")
        return 2
    cfg = json.loads(path.read_text(encoding="utf-8"))
    args = [str(x) for x in cfg.get("args") or []]
    pack = Path(args[args.index("--pack") + 1]) if "--pack" in args else None
    exe = Path(cfg.get("exe") or "")
    tok = Path(cfg.get("tokenizer") or "")
    missing = [str(p) for p in (exe, tok / "vocab.json", pack / "tensors.txt" if pack else None) if p and not p.is_file()]
    if missing:
        say("The prepared files are incomplete:")
        for m in missing:
            say("  missing " + m)
        say("Run PREPARE-DS41.bat again after the files are in place.")
        return 2
    others = [p for p in psutil.process_iter(["pid", "name"])
              if (p.info["name"] or "").lower() in ("strata.exe", "strata-dsv41.exe")]
    if others:
        say("Another Strata engine is already running: " + ", ".join(f"{p.info['name']} (PID {p.info['pid']})" for p in others))
        say("Stop it first: DeepSeek alone needs about 120 GB of RAM and the card's memory.")
        return 2
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", a.port))
        except OSError:
            say(f"Port {a.port} is already in use; stop the other server first.")
            return 2
    vram = args[args.index("--vram-experts") + 1] if "--vram-experts" in args else "auto"
    dspark = args[args.index("--dspark") + 1] if "--dspark" in args else "auto"
    say(f"DeepSeek-V4.1-Flash, {a.mode.upper()} mode: experts in VRAM {vram}, DSpark {dspark}")
    say(f"API: http://127.0.0.1:{a.port}/v1   (OpenAI and Anthropic compatible)")
    say("Loading takes a few minutes; the window stays open. Close it or press Ctrl+C to stop.")
    if a.check:
        say("check OK")
        return 0
    return subprocess.call([sys.executable, str(ROOT / "serve" / "server.py"), "--engine", "strata",
                            "--config", str(path), "--host", "127.0.0.1", "--port", str(a.port)])


if __name__ == "__main__":
    sys.exit(main())
