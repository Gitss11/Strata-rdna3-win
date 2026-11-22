#!/usr/bin/env python3
"""Sequential, isolated Windows tuning; never edits the production configuration."""
import argparse
import copy
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import statistics
import subprocess
import sys
import time
import urllib.request

import psutil

if sys.platform == "win32" and not sys.flags.utf8_mode:
    raise RuntimeError("Run with python -X utf8 so the repository tokenizer reads UTF-8 vocabulary files correctly")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "rdna3"))
import bench
import run as launcher


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def set_arg(cfg, name, value):
    args = cfg["args"]
    if name in args:
        args[args.index(name) + 1] = str(value)
    else:
        args.extend([name, str(value)])


def exact_prompt(enc, model, target, repeat, kind):
    if kind == "english":
        return bench.exact_prompt(enc, model, target, repeat)
    from serve.frontend import openai_to_messages
    task = {
        "chinese": "先按顺序列出全部三个秘密代码，然后用中文写一份至少三千字的仓库盘点、差异调查和库存审计操作指南，详细解释步骤、异常案例和复核方法。不要列完代码就停止。",
        "code": "First list all three secret codes in a Python comment. Then write a complete Python inventory auditing module with dataclasses, CSV import, validation, reconciliation, reporting, and extensive unittest cases. Write at least 200 lines and do not stop after the codes.",
    }[kind]

    def count(text):
        return len(enc.encode_prompt(*openai_to_messages(bench.payload(model, text, 384))))

    def build(n, padding=0):
        lines = [f"Record {i}: warehouse cedar has blue crates and green labels; inventory is checked daily." for i in range(n)]
        for i, code in zip([0, n // 2, n - 1], bench.CODES):
            lines[i] += " Secret code: " + code + "."
        return f"Benchmark {kind} trial {repeat}. Read all records.\n" + "\n".join(lines) + "\nPadding:" + " x" * padding + "\n" + task

    lo, hi = 3, max(4, target // 10)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if count(build(mid)) <= target:
            lo = mid
        else:
            hi = mid - 1
    text = build(lo, target - count(build(lo)))
    if count(text) != target:
        raise ValueError(f"Wrong prompt length: {kind} {target}")
    return text


def stop_owned(proc):
    try:
        children = psutil.Process(proc.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        children = []
    if proc.poll() is None:
        try:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
            proc.wait(timeout=25)
        except (OSError, subprocess.TimeoutExpired):
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)
    # Windows denies OpenProcess on some already-exited children. Enumerate live PIDs
    # instead of asking psutil.wait() to reopen dead processes. A real denial is not bypassed.
    def live_owned():
        live = set(psutil.pids())
        return [p for p in children if p.pid in live]

    deadline = time.monotonic() + 15
    while live_owned() and time.monotonic() < deadline:
        time.sleep(0.2)
    alive = live_owned()
    for child in alive:
        try:
            child.terminate()
        except psutil.NoSuchProcess:
            pass
    deadline = time.monotonic() + 10
    while live_owned() and time.monotonic() < deadline:
        time.sleep(0.2)
    if live_owned():
        raise RuntimeError(f"Owned processes still running: {[p.pid for p in live_owned()]}")


def log_metrics(text):
    result = {}
    patterns = {
        "cache_slots": r"expert cache (\d+) slots,",
        "cache_gib": r"expert cache \d+ slots, ([\d.]+) GiB",
        "free_vram_mib": r"(\d+) MiB of VRAM free with everything loaded",
        "drafts_accepted": r"drafts accepted (\d+) of \d+",
        "drafts_proposed": r"drafts accepted \d+ of (\d+)",
        "cache_hit_pct": r"decode expert cache hit rate: ([\d.]+)%",
    }
    for name, pattern in patterns.items():
        matches = re.findall(pattern, text)
        if matches:
            result[name] = float(matches[-1])
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variants", required=True, help="workers:spec pairs, comma separated")
    ap.add_argument("--suite", choices=["screen", "long", "confirm"], default="screen")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--expert-cache", default="3300", help="fixed byte-budget slots for fair screening; auto for production confirmation")
    ap.add_argument("--conversation-cache-mib", type=int, default=0)
    ap.add_argument("--startup-retries", type=int, choices=[0, 1], default=0,
                    help="Optional one engine restart via the server after a recorded cold-start failure")
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=47832)
    ap.add_argument("--host-core", choices=["first", "sibling"], default="first")
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() in ("strata.exe", "strata-vision.exe", "strata-vision-hip.exe"):
            raise RuntimeError("An existing Strata engine is running; refusing to compete with it")
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", a.port))
    source = ROOT / "rdna3/configs/q4-1gpu.json.vision-cpu"
    original = source.read_bytes()
    backup = out / "original-vision-cpu.json"
    if not backup.exists():
        backup.write_bytes(original)
    cfg = json.loads(original)
    cfg = launcher.fill(cfg, {"@STRATA@": str(ROOT), "@DATA@": "O:\\Strata-data"})
    cfg["gpu"] = [0]
    build = json.loads((ROOT / "engine/BUILD.json").read_text())
    cfg["lib_dirs"] = [str(ROOT / "engine" / d) for d in build.get("lib_dirs", [])]
    launcher.windows_engine(cfg, build)
    # Both arms use the same cache budget; disable conversation reuse to measure full prompts.
    set_arg(cfg, "--expert-cache", a.expert_cache)
    set_arg(cfg, "--conversation-cache-mib", a.conversation_cache_mib)
    set_arg(cfg, "--host-core", a.host_core)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    env.pop("STRATA_API_KEY", None)
    meta = {"suite": a.suite, "variants": a.variants, "repeats": a.repeats, "temperature": a.temperature,
            "startup_retries": a.startup_retries,
            "expert_cache": a.expert_cache, "conversation_cache_mib": a.conversation_cache_mib, "host_core": a.host_core,
            "original_sha256": hashlib.sha256(original).hexdigest(),
            "engine_sha256": hashlib.sha256(Path(cfg["exe"]).read_bytes()).hexdigest(),
            "build": build, "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "notes": "Temperature recorded above, seed 42, thinking off; every measured request must report zero reused tokens. Cache budgets are recorded above. Fixed expert byte budgets remove auto-cache sizing variation."}
    save(out / "meta.json", meta)
    print(f"Preparing {a.suite} prompts", flush=True)
    enc = bench.encoder(cfg)
    cells = [("chinese", 8192), ("english", 32768), ("code", 32768)]
    if a.suite == "long":
        cells = [("english", 261632)]
    elif a.suite == "confirm":
        cells = [("chinese", 8192), ("code", 32768), ("english", 131072), ("english", 261632)]
    prompts = {(kind, n, r): exact_prompt(enc, cfg["model_name"], n, r, kind)
               for kind, n in cells for r in range(a.repeats)}
    warm = exact_prompt(enc, cfg["model_name"], 16384, 999, "english")
    all_rows, summaries = [], []
    for variant in a.variants.split(","):
        workers, spec = map(int, variant.split(":"))
        label = f"w{workers}-s{spec}"
        dest = out / label
        dest.mkdir(exist_ok=True)
        if (dest / "summary.json").exists():
            raise RuntimeError(f"Refusing to overwrite completed result {dest}")
        arm = copy.deepcopy(cfg)
        set_arg(arm, "--pool-workers", workers)
        set_arg(arm, "--spec", spec)
        arm["log"] = str(dest / "engine.log")
        save(dest / "config.json", arm)
        argv = [sys.executable, str(ROOT / "serve/server.py"), "--engine", "strata", "--config", str(dest / "config.json"),
                "--host", "127.0.0.1", "--port", str(a.port), "--shutdown-timeout", "0"]
        print(f"START {label}", flush=True)
        t0 = time.monotonic()
        proc = None
        rows = []
        try:
            with (dest / "server.log").open("w", encoding="utf-8") as stream:
                proc = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
                save(dest / "process.json", {"pid": proc.pid, "argv": argv})
                deadline = time.monotonic() + 480
                while True:
                    if proc.poll() is not None:
                        raise RuntimeError(f"Server exited {proc.returncode}; inspect {dest}")
                    try:
                        with urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=2) as response:
                            observed = json.load(response)
                        save(dest / "models.json", observed)
                        if not observed.get("data"):
                            raise RuntimeError("No model advertised")
                        break
                    except (OSError, TimeoutError):
                        if time.monotonic() > deadline:
                            raise TimeoutError("Server did not become ready")
                        time.sleep(1)
                ready_s = time.monotonic() - t0
                print(f"READY {label} {ready_s:.1f}s; warm-up", flush=True)
                for attempt in range(a.startup_retries + 1):
                    try:
                        cold_value = bench.request(a.port, bench.payload(arm["model_name"], bench.WARMUP, 128))
                        save(dest / "cold-warmup.json", cold_value)
                        if cold_value["usage"].get("completion_tokens") != 128 or not cold_value["timings"].get("predicted_per_second"):
                            raise RuntimeError("Short warm-up validation failed")
                        break
                    except RuntimeError as error:
                        save(dest / f"cold-failure-{attempt}.json", {"error": repr(error)})
                        if attempt == a.startup_retries:
                            raise
                        print(f"Recorded cold-start failure {label}; one explicit server-managed engine restart", flush=True)
                warm_value = bench.request(a.port, bench.payload(arm["model_name"], warm, 256))
                save(dest / "warmup.json", warm_value)
                if (warm_value["usage"].get("prompt_tokens") != 16384 or
                    warm_value["usage"].get("completion_tokens") != 256 or
                    warm_value["timings"].get("cache_n") or
                    not all(code in warm_value["content"] for code in bench.CODES)):
                    raise RuntimeError("Warm-up validation failed")
                for kind, n in cells:
                    for r in range(a.repeats):
                        log_before = Path(arm["log"]).stat().st_size
                        body = bench.payload(arm["model_name"], prompts[kind, n, r], 384)
                        body["temperature"] = a.temperature
                        value = bench.request(a.port, body)
                        usage, timings = value["usage"], value["timings"]
                        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
                        checks = {"exact_input": usage.get("prompt_tokens") == n and timings.get("prompt_n") == n,
                                  "uncached": not cached and not timings.get("cache_n"),
                                  "output_length": usage.get("completion_tokens") == 384,
                                  "retrieval": all(code in value["content"] for code in bench.CODES)}
                        if kind == "chinese":
                            checks["language"] = len(re.findall(r"[\u4e00-\u9fff]", value["content"])) > 100
                        if kind == "code":
                            checks["code_output"] = any(x in value["content"] for x in ("import ", "class ", "def "))
                        value.update(checks=checks, kind=kind, target=n, repeat=r)
                        save(dest / f"{kind}-{n}-r{r}.json", value)
                        log_bytes = Path(arm["log"]).read_bytes()
                        startup = log_metrics(log_bytes[:log_before].decode("utf-8", errors="replace"))
                        startup = {k: v for k, v in startup.items() if k in ("cache_slots", "cache_gib", "free_vram_mib")}
                        current = log_metrics(log_bytes[log_before:].decode("utf-8", errors="replace"))
                        row = {"variant": label, "kind": kind, "tokens": n, "repeat": r,
                               "prefill": timings["prompt_per_second"], "decode": timings["predicted_per_second"],
                               "ttft_s": value["ttft_s"], "wall_s": value["wall_s"], "passed": all(checks.values()),
                               "output_sha256": hashlib.sha256(value["content"].encode()).hexdigest(), **startup, **current}
                        row["drafts_accepted"] = timings.get("draft_n_accepted")
                        row["drafts_proposed"] = timings.get("draft_n")
                        rows.append(row)
                        all_rows.append(row)
                        save(out / "rows.json", all_rows)
                        print(f"RESULT {label} {kind} {n} r{r} pp={row['prefill']:.1f} dec={row['decode']:.2f} TTFT={row['ttft_s']:.2f}s {'PASS' if row['passed'] else 'FAIL'}", flush=True)
                        if not row["passed"]:
                            raise RuntimeError(f"Validation failed: {checks}")
                summary = {"variant": label, "ready_s": ready_s, "passed": True, "cells": []}
                for kind, n in cells:
                    group = [x for x in rows if x["kind"] == kind and x["tokens"] == n]
                    summary["cells"].append({"kind": kind, "tokens": n, "prefill": statistics.median(x["prefill"] for x in group),
                        "decode": statistics.median(x["decode"] for x in group), "ttft_s": statistics.median(x["ttft_s"] for x in group),
                        "decode_min": min(x["decode"] for x in group), "decode_max": max(x["decode"] for x in group),
                        "cache_slots": group[0].get("cache_slots"), "free_vram_mib": group[0].get("free_vram_mib")})
                save(dest / "summary.json", summary)
                summaries.append(summary)
                save(out / "summary.json", summaries)
                print(f"DONE {label} " + json.dumps(summary["cells"], ensure_ascii=False), flush=True)
        except BaseException as exc:
            save(dest / "error.json", {"error": repr(exc), "rows_completed": len(rows)})
            raise
        finally:
            if proc is not None:
                stop_owned(proc)
                print(f"STOPPED {label}", flush=True)
    with (out / "rows.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for row in all_rows for k in row)))
        writer.writeheader()
        writer.writerows(all_rows)
    if source.read_bytes() != original:
        raise RuntimeError("Production template changed during test")
    print("ALL COMPLETE; production configuration unchanged", flush=True)


if __name__ == "__main__":
    main()
