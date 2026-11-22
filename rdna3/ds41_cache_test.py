#!/usr/bin/env python3
"""Compare the RAM-store size and VRAM reserve on the GPU config, and cache 48 GB on the CPU config."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rdna3"))
import ds41_server_test as test


def set_arg(args: list[str], flag: str, *values: str) -> list[str]:
    out, i = [], 0
    while i < len(args):
        if args[i] == flag:
            i += 1 + (1 if i + 1 < len(args) and not args[i + 1].startswith("--") else 0)
            continue
        out.append(args[i])
        i += 1
    return out + [flag, *values]


def base_gpu() -> dict:
    cfg = json.loads((ROOT / "rdna3" / "configs" / "dsv41-gpu.json").read_text(encoding="utf-8"))
    cfg.pop("tuned", None)
    args = cfg["args"]
    for flag in ("--dspark", "--dspark-conf", "--dspark-block", "--ssd-cache", "--reserve-mib"):
        args = set_arg(args, flag) if flag in ("--dspark", "--dspark-conf", "--dspark-block") else args
    # set_arg above only removes dspark flags cleanly; remove the other value flags by hand
    def drop(a, flag):
        out, i = [], 0
        while i < len(a):
            if a[i] == flag:
                i += 2
                continue
            out.append(a[i])
            i += 1
        return out
    for flag in ("--dspark", "--dspark-conf", "--dspark-block", "--ssd-cache", "--reserve-mib"):
        args = drop(args, flag)
    args += ["--dspark", "none", "--ssd-cache", "48"]
    cfg["args"] = args
    return cfg


def main() -> int:
    out = ROOT / "rdna3" / "results"
    results = []
    for name, reserve in (("gpu-cache48-r1024", "1024"), ("gpu-cache48-r2048", "2048")):
        cfg = base_gpu()
        cfg["args"] += ["--reserve-mib", reserve]
        test.wait_no_engine()
        print(f"=== {name} ===", flush=True)
        try:
            results.append(test.variant(name, cfg, 47846, 3, 4))
        except Exception as e:                              # noqa: BLE001
            results.append({"name": name, "error": repr(e)})
            print(f"{name} FAILED: {e}", flush=True)
        (out / "ds41-cache-test.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    cpu = json.loads((ROOT / "rdna3" / "configs" / "dsv41-cpu.json").read_text(encoding="utf-8"))
    args = cpu["args"]
    args = [a for a in args if a not in ("--ssd-cache",)]
    # drop an existing --ssd-cache value if present
    out_args, i = [], 0
    while i < len(args):
        if args[i] == "--ssd-cache":
            i += 2
            continue
        out_args.append(args[i])
        i += 1
    cpu["args"] = out_args + ["--ssd-cache", "48"]
    test.wait_no_engine()
    print("=== cpu-cache48 ===", flush=True)
    try:
        results.append(test.variant("cpu-cache48", cpu, 47848, 3, 4))
    except Exception as e:                                  # noqa: BLE001
        results.append({"name": "cpu-cache48", "error": repr(e)})
        print(f"cpu-cache48 FAILED: {e}", flush=True)
    (out / "ds41-cache-test.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
