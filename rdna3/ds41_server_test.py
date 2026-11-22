#!/usr/bin/env python3
"""Controlled server test for the two DeepSeek modes: warm-up, then medians; no config is changed in place."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import signal
import socket
import statistics
import subprocess
import sys
import time
import urllib.request

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rdna3"))
import bench

CFG = ROOT / "rdna3" / "configs"
OUT = ROOT / "rdna3" / "results"
PROMPT = ("Explain in detail how a refrigerator works: the compressor, condenser, expansion valve and evaporator, "
          "the thermodynamics, common faults and efficiency. Use at least 300 words.")


def say(line: str = "") -> None:
    print(line, flush=True)


def engines() -> list[psutil.Process]:
    return [p for p in psutil.process_iter(["pid", "name"])
            if (p.info["name"] or "").lower() in ("strata.exe", "strata-dsv41.exe")]


def wait_no_engine(seconds: int = 30) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not engines():
            return
        time.sleep(0.5)
    for p in engines():
        if (p.info["name"] or "").lower() == "strata-dsv41.exe":      # our test engine
            try:
                p.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    time.sleep(2)
    left = engines()
    if left:
        raise RuntimeError("engines still running: " + ", ".join(f"{p.info['name']} (PID {p.info['pid']})" for p in left))


def stop_owned(proc: subprocess.Popen) -> None:
    try:
        children = psutil.Process(proc.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        children = []
    if proc.poll() is None:
        try:                                              # let the server close its engine itself
            proc.send_signal(signal.CTRL_BREAK_EVENT)
            proc.wait(timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            try:
                proc.terminate()
            except psutil.NoSuchProcess:
                pass
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                try:
                    proc.kill()
                except psutil.NoSuchProcess:
                    pass
                proc.wait(timeout=10)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        live = set(psutil.pids())
        remaining = [c for c in children if c.pid in live]
        if not remaining:
            break
        for c in remaining:
            try:
                c.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass                                       # an exiting child refuses OpenProcess
        time.sleep(0.5)
    for c in children:
        if c.pid in set(psutil.pids()):
            try:
                c.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass


def wait_ready(proc: subprocess.Popen, port: int, timeout: int = 1200) -> None:
    deadline = time.monotonic() + timeout
    while True:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited {proc.returncode}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=3) as r:
                if json.load(r).get("data"):
                    return
        except OSError:
            if time.monotonic() > deadline:
                raise TimeoutError("server did not become ready")
            time.sleep(1)


def variant(name: str, cfg: dict, port: int, warmups: int, runs: int) -> dict:
    cfg = copy.deepcopy(cfg)
    cfg["log"] = str(OUT / f"ds41-server-{name}.engine.log")
    path = OUT / f"ds41-server-{name}.json"
    path.write_text(json.dumps(cfg, indent=1) + "\n", encoding="utf-8")
    log = (OUT / f"ds41-server-{name}.server.log").open("w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(ROOT / "serve" / "server.py"), "--engine", "strata",
                             "--config", str(path), "--host", "127.0.0.1", "--port", str(port)],
                            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        wait_ready(proc, port)
        model = cfg.get("model_name")
        for w in range(warmups):
            warm = bench.request(port, bench.payload(model, PROMPT, 128))
            say(f"{name}: warm-up {w + 1} {warm['timings'].get('predicted_per_second', 0):.2f} tok/s, "
                f"prompt {warm['usage'].get('prompt_tokens')}")
        speeds, rows = [], []
        for i in range(runs):
            v = bench.request(port, bench.payload(model, PROMPT, 128))
            pp, dec = v["timings"].get("prompt_per_second", 0), v["timings"].get("predicted_per_second", 0)
            rows.append({"prefill": pp, "decode": dec, "ttft_s": v["ttft_s"], "wall_s": v["wall_s"],
                         "prompt_tokens": v["usage"].get("prompt_tokens"),
                         "completion_tokens": v["usage"].get("completion_tokens")})
            speeds.append(dec)
            say(f"{name} run {i + 1}: prefill {pp:.1f} tok/s, decode {dec:.2f} tok/s, "
                f"tokens {v['usage'].get('prompt_tokens')}->{v['usage'].get('completion_tokens')}")
        return {"name": name, "warmup_decode": warm["timings"].get("predicted_per_second"),
                "decode_median": statistics.median(speeds), "decode_min": min(speeds), "decode_max": max(speeds),
                "rows": rows}
    finally:
        stop_owned(proc)
        log.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--runs", type=int, default=4)
    ap.add_argument("--port", type=int, default=47843)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    cpu = json.loads((CFG / "dsv41-cpu.json").read_text(encoding="utf-8"))
    gpu = copy.deepcopy(json.loads((CFG / "dsv41-gpu.json").read_text(encoding="utf-8")))
    raw = gpu["args"]
    args = []
    i = 0
    while i < len(raw):
        if raw[i] in ("--dspark", "--dspark-conf", "--dspark-block"):
            i += 2
            continue
        args.append(raw[i])
        i += 1
    gpu["args"] = args + ["--dspark", "on", "--dspark-conf", "0.65", "--dspark-block", "3"]
    standard = copy.deepcopy(gpu)
    args = []
    skip = 0
    raw = standard["args"]
    i = 0
    while i < len(raw):
        if raw[i] in ("--dspark", "--dspark-conf", "--dspark-block"):
            i += 2
            continue
        args.append(raw[i])
        i += 1
    args += ["--dspark", "none"]
    standard["args"] = args
    standard.pop("tuned", None)
    results = []
    for name, cfg, port in (("gpu-standard", standard, a.port), ("gpu-dspark", gpu, a.port + 1),
                            ("cpu", cpu, a.port + 2)):
        wait_no_engine()
        say(f"=== {name} on port {port} ===")
        try:
            results.append(variant(name, cfg, port, a.warmup, a.runs))
        except Exception as e:                              # noqa: BLE001 - one mode failing must not hide the others
            results.append({"name": name, "error": repr(e)})
            say(f"{name} FAILED: {e}")
        (OUT / "ds41-server-test.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    say("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
