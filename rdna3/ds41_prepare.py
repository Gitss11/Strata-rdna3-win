#!/usr/bin/env python3
"""Prepare a DeepSeek-V4.1-Flash pack from files already on this PC and write the two launch configs.

Nothing is downloaded.  The default is the Coder release: 5 model shards (shard 1 is the metadata) plus the Engram
file as shard 6, 192 of 384 experts per layer, no DSpark.  The general IST-DAS sets (2.00/2.25/1.75) are also
accepted.  The script checks sizes and the Engram SHA-256, builds the pack, copies the hot-expert profile (general
sets only), asks strata-dsv41 --pack-info to check every file, optionally runs the 16-word smoke test, and writes
rdna3/configs/dsv41-gpu.json and dsv41-cpu.json.

    python -X utf8 rdna3/ds41_prepare.py --check-only
    python -X utf8 rdna3/ds41_prepare.py
    python -X utf8 rdna3/ds41_prepare.py --set 2.00 --accept-engram --skip-smoke

The two modes are expert placement: GPU keeps as many experts in VRAM as fit; CPU keeps none there and frees the
card, at the cost of speed.  Pictures are off in this engine version.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "engine-dsv41" / "strata-dsv41.exe"
PROFILES = ROOT / "data" / "dsv41"
MODEL_DEFAULT = Path(r"O:\Strata-data\models\ISTA-DASLabDeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder")
SHARED_DEFAULT = Path(r"O:\Strata-data\models\deepseek-v4.1-flash-shared")
PACK_DEFAULT = Path(r"O:\Strata-data\packs\deepseek-v4.1-flash-{set}")

SETS = {
    "coder": {
        "repo": "ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-GGUF", "quant": "IQ2_XXS",
        "prefix": "DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-",
        "split": 6, "subdir": "IQ2_XXS", "engram_is_shard": True,
        "shards": {
            1: (5780704, "108e63d27240da2d99846250727a7b282e05a7fdf2448435e81904b9a98d8a4a"),
            2: (19776064960, "75079999eb3a492ad695f3466fd6a068a1cf1920980eac1c7f51406363fadf7a"),
            3: (19939989696, "ea964e525922f36d3b984299c1a5bb8d896f50b9c2942364cd221c37863331f2"),
            4: (19682533472, "2d95806d186597cb0ea32635c92f0b66a9a6afae1a399ff74b13aebaa4ac7a52"),
            5: (12719198624, "3665b48c3bd46330780caf286ee40a087ac11499e5b7df8c943b098d10f426d4"),
        },
        "engram": (110595290816, "3dac4c54893ad7aa89103c0028500eadc78e74112cef3a2930a97e67dc9fb4f3"),
        "meta": False, "dspark": False, "profile": None, "cpu_fits": True,
        "model_name": "deepseek-v4.1-flash-coder",
    },
    "2.00": {
        "repo": "ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-GGUF", "quant": "IQ2_XXS",
        "prefix": "DeepSeek-V4.1-Flash-1017-GSQ-RCO-",
        "split": 4, "subdir": "", "engram_is_shard": False,
        "shards": {
            1: (39075714624, "d46efb67ccffd8fb5d7f18b423896381b9e06d8491e161c370ddf3b05b07e050"),
            2: (39388449504, "cec1b2c3da429dc768b8bb9bc4dc4403d81f74d34db660a6a34ee3e555bf2c70"),
            3: (39246891616, "9d9c2140fcb134a0b9a74dedd0e5167e68077af6d08ce7f856bce112f0a35dd3"),
            4: (20527837312, "9b790a2297ed3cdede379fc984f4a52bb95f3b23724c797af11d1fa6a69db059"),
        },
        "engram": (110595290816, "eb19f30d368d393784e1fc54fdfaffc427ebb2110bf3762fdf5a8fbb9a2d740a"),
        "meta": True, "dspark": True, "profile": "profile-2.00.bin", "cpu_fits": False,
        "model_name": "deepseek-v4.1-flash",
    },
    "2.25": {
        "repo": "ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-GGUF", "quant": "IQ2_XS",
        "prefix": "DeepSeek-V4.1-Flash-1017-GSQ-RCO-",
        "split": 4, "subdir": "", "engram_is_shard": False,
        "shards": {
            1: (39535776992, "4c65307992ab586c527ca1f6f64062aa96a33b23c02b7fed103f45f75e854798"),
            2: (39494617536, "933461a974fcccee741bf2f9798201e72ab4aa3f8a952be56f849896ca6ea30e"),
            3: (39423838496, "bbf91fa346a85ebaf32dd4fd5c456b534d780d381e54f46ac90783a481373240"),
            4: (36771591232, "e5b2f8781fab688cd4bc3bc7a69651b5dbb90ed94965657c6bead8bb4774f3cf"),
        },
        "engram": (110595290816, "eb19f30d368d393784e1fc54fdfaffc427ebb2110bf3762fdf5a8fbb9a2d740a"),
        "meta": True, "dspark": True, "profile": "profile-2.25.bin", "cpu_fits": False,
        "model_name": "deepseek-v4.1-flash",
    },
    "1.75": {
        "repo": "ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-GGUF", "quant": "IQ1_M",
        "prefix": "DeepSeek-V4.1-Flash-1017-GSQ-RCO-",
        "split": 4, "subdir": "", "engram_is_shard": False,
        "shards": {
            1: (39358830464, "6e3f0d5ff53d00428ec32c079db9e8255cb410ccaa435e5342aaa8a47fe1339d"),
            2: (39176113248, "34d68c99fdae9948f9f0af0dafe308e805ce0a78d2c48641b24cc57242fdc0af"),
            3: (39997334720, "a08468c83955e0c4d3a9eb3f7b86c45b7bbac55d99c4640039a296a8a4b327ea"),
            4: (2188841824, "b05f26a92325aa6845cebcb3ec1f93d2e65ebf89bdc3f805695960d2f0681832"),
        },
        "engram": (110595290816, "eb19f30d368d393784e1fc54fdfaffc427ebb2110bf3762fdf5a8fbb9a2d740a"),
        "meta": True, "dspark": True, "profile": "profile-2.00.bin", "cpu_fits": True,
        "model_name": "deepseek-v4.1-flash",
    },
}
ENGRAM_NAME = "DeepSeek-V4.1-Flash-Engram-IQ4_NL.gguf"
META_NAME = "DeepSeek-V4.1-Flash-1017-UD-Q8_K_XL-00001-of-00009.gguf"
META = (5780589, "cc15d470afcb030558bbc4d8e2ccd840182e2e95de1a95198138efe63a5fd99f")
DSPARK_NAME = "dspark-DeepSeek-V4.1-Flash-1017-Q8_0.gguf"
DSPARK = (7976914240, "6ba6ac1b331c540691a209e7fc97dec2a24e295acb1e755c84c7d24a4373927a")
HF_UNSLOTH = "unsloth/DeepSeek-V4.1-Flash-1017-GGUF"


def say(line: str = "") -> None:
    print(line, flush=True)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def size_ok(path: Path, want: int, what: str) -> bool:
    got = path.stat().st_size
    if got != want:
        say(f"  BAD {what}: {path.name} is {got} bytes, expected {want}")
        return False
    return True


def one(paths: list[Path], what: str, exact: str | None = None) -> Path | None:
    paths = [p for p in paths if p.is_file()]
    if exact:
        exact_paths = [p for p in paths if p.name == exact]
        if len(exact_paths) == 1:
            return exact_paths[0]
    if len(paths) == 1:
        return paths[0]
    if not paths:
        say(f"  MISSING {what}")
        return None
    say(f"  AMBIGUOUS {what}: " + ", ".join(p.name for p in paths))
    return None


def find_shards(model: Path, spec: dict) -> list[Path] | None:
    rx = re.compile(rf"-{re.escape(spec['quant'])}-(\d{{5}})-of-{spec['split']:05d}\.gguf$", re.I)
    found: dict[int, Path] = {}
    for p in model.rglob("*.gguf"):
        m = rx.search(p.name)
        if m and int(m.group(1)) <= max(spec["shards"]):
            found[int(m.group(1))] = p
    want = sorted(spec["shards"])
    if sorted(found) != want:
        have = ", ".join(str(i) for i in sorted(found)) or "none"
        sub = (spec["subdir"] + "/") if spec["subdir"] else ""
        say(f"  MISSING model shards in {model} (found: {have})")
        say(f"  expected {sub}{spec['prefix']}{spec['quant']}-00001..{max(want):05d}-of-{spec['split']:05d}.gguf from {spec['repo']}")
        return None
    return [found[i] for i in want]


def link_into(src: Path, dest: Path) -> Path:
    """A same-volume hardlink the engine's pack-info resolves by file name; no 110 GB copy."""
    if dest.exists():
        return dest
    try:
        os.link(src, dest)
    except OSError as e:
        say(f"  cannot hardlink {src} -> {dest}: {e}")
        say("  put the file there on the same volume (a hardlink, not a copy) and run again.")
        raise SystemExit(2) from None
    say(f"  hardlinked {src.name} -> {dest}")
    return dest


def engine_env() -> dict:
    env = dict(os.environ, PYTHONUTF8="1")
    for d in (EXE.parent, ROOT / "engine", ROOT / "engine" / "rocm" / "bin"):
        env["PATH"] = str(d) + os.pathsep + env.get("PATH", "")
    return env


def run(cmd: list[str], timeout: int) -> tuple[int, str]:
    say("  $ " + " ".join(str(x) for x in cmd))
    p = subprocess.run(cmd, cwd=ROOT, env=engine_env(), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    text = (p.stdout or "") + (p.stderr or "")
    say(text.rstrip())
    return p.returncode, text


def write_configs(pack: Path, spec: dict, dspark: bool, context: int, port: int) -> None:
    cfg_dir = ROOT / "rdna3" / "configs"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    libs = [str(EXE.parent), str(ROOT / "engine"), str(ROOT / "engine" / "rocm" / "bin")]
    # No --cpu-threads: the engine's default is one per physical core, and TUNE-DS41.bat can test
    # the physical count against every logical thread.
    common = ["--pack", str(pack), "--max-context", str(context), "--eos", "1", "--ssd-cache", "48"]
    gpu_args = common + ["--vram-experts", "1.0", "--reserve-mib", "2048",
                         "--dspark", "auto" if dspark else "none"]
    if dspark:
        gpu_args += ["--dspark-conf", "0.65"]
    cpu_args = common + ["--vram-experts", "0", "--reserve-mib", "2048", "--dspark", "none"]
    for mode, args, log in (("gpu", gpu_args, "dsv41-gpu.log"), ("cpu", cpu_args, "dsv41-cpu.log")):
        cfg = {"exe": str(EXE), "args": args, "cwd": str(ROOT), "tokenizer": str(pack / "tokenizer"),
               "model_name": spec["model_name"], "arch": "deepseek41",
               "log": str(ROOT / "rdna3" / log), "lib_dirs": libs, "port": port,
               "engine_ready_s": 3600, "backend": "hip", "gpu": 0, "gpus_asked": True,
               "host": "127.0.0.1", "open_browser": False}
        (cfg_dir / f"dsv41-{mode}.json").write_text(json.dumps(cfg, indent=1) + "\n", encoding="utf-8")
        say(f"  wrote {cfg_dir / ('dsv41-' + mode + '.json')}")
    if spec["cpu_fits"]:
        say("  CPU mode: the experts are expected to fit in 128 GB of RAM; it frees the card's expert memory.")
    else:
        say("  NOTE: CPU mode with this general set puts more experts on the CPU than 128 GB of RAM holds; it will")
        say("        read some from the SSD.  For a CPU-only-expert mode that fits, use the 1.75 bpw set.")
    say(f"  GPU mode: max experts in VRAM, DSpark {'auto' if dspark else 'off'}, 2 GiB reserved, 48 GB RAM store.")
    say(f"  CPU mode: no experts in VRAM, DSpark off, 2 GiB reserved, 48 GB RAM store.")
    say("  CPU threads: the engine default (one per physical core); TUNE-DS41.bat tests every logical thread too.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model-dir", default=str(MODEL_DEFAULT))
    ap.add_argument("--shared-dir", default=str(SHARED_DEFAULT))
    ap.add_argument("--set", choices=["coder", "2.00", "2.25", "1.75"], default="coder")
    ap.add_argument("--pack", default=None, help="default O:\\Strata-data\\packs\\deepseek-v4.1-flash-<set>")
    ap.add_argument("--context", type=int, default=8192, help="the checked size is 8192")
    ap.add_argument("--port", type=int, default=47841)
    ap.add_argument("--check-only", action="store_true", help="find and verify the files, change nothing")
    ap.add_argument("--accept-engram", action="store_true", help="continue although the Engram hash is not this set's official one")
    ap.add_argument("--rebuild", action="store_true", help="delete and rebuild an existing pack folder")
    ap.add_argument("--skip-smoke", action="store_true", help="skip the 16-word test after packing")
    ap.add_argument("--engine", default=str(EXE))
    a = ap.parse_args()
    model = Path(a.model_dir).expanduser().resolve()
    shared = Path(a.shared_dir).expanduser().resolve()
    spec = SETS[a.set]
    pack_model = (model / spec["subdir"]).resolve() if spec["subdir"] else model
    pack = Path(a.pack).expanduser().resolve() if a.pack else Path(str(PACK_DEFAULT).format(set=a.set))
    exe = Path(a.engine).expanduser().resolve()
    say(f"DeepSeek-V4.1-Flash {a.set}: model {model}")
    say(f"shared files: {shared}")
    if not model.is_dir():
        say(f"  MISSING model folder: {model}")
        return 2
    if not exe.is_file():
        say(f"  MISSING engine: {exe} (build it with rdna3\\build-dsv41-hip-local.bat)")
        return 2
    ok = True
    shards = find_shards(pack_model, spec)
    if shards is None:
        ok = False
    else:
        for i, p in enumerate(shards, 1):
            say(f"  shard {i}: {p}")
            ok = size_ok(p, spec["shards"][i][0], f"shard {i}") and ok
    engram = one(list(model.rglob("*Engram*IQ4_NL*.gguf")) + list(shared.rglob("*Engram*IQ4_NL*.gguf")),
                 "Engram table", ENGRAM_NAME)
    if engram is None:
        ok = False
    else:
        say(f"  Engram: {engram}")
        ok = size_ok(engram, spec["engram"][0], "Engram") and ok
        if engram.name != ENGRAM_NAME:
            say(f"  NOTE: the official name is {ENGRAM_NAME}; this file is {engram.name}.")
    meta = None
    if spec["meta"]:
        meta = one(list(model.rglob(f"*{META_NAME}")) + list(shared.rglob(f"*{META_NAME}")),
                   "Engram metadata shard (UD-Q8_K_XL shard 1)", META_NAME)
        if meta is None:
            say(f"  get the 5.8 MB metadata shard from {HF_UNSLOTH} (UD-Q8_K_XL/{META_NAME})")
            ok = False
        else:
            say(f"  metadata: {meta}")
            ok = size_ok(meta, META[0], "metadata") and ok
    mm = one(list(model.rglob("mmproj*DeepSeek*.gguf")) + list(shared.rglob("mmproj*DeepSeek*.gguf")),
             "DeepSeek mmproj (optional, pictures stay off)", None)
    if mm is not None:
        say(f"  mmproj: {mm} (packed, but the server starts with pictures off)")
    else:
        say("  no DeepSeek mmproj found; the packer may otherwise pick another mmproj from the parent folder.")
    engram_pack = engram
    mm_pack = mm
    dspark = None
    if spec["dspark"]:
        dspark = one(list(model.rglob("dspark-*.gguf")) + list(shared.rglob("dspark-*.gguf")),
                     "DSpark drafter", DSPARK_NAME)
        if dspark is None:
            say("  optional DSpark drafter absent; GPU mode will start with --dspark none (slower drafts).")
            say(f"  get it from {HF_UNSLOTH} ({DSPARK_NAME}, 8 GB) if wanted.")
        else:
            say(f"  DSpark: {dspark}")
            ok = size_ok(dspark, DSPARK[0], "DSpark") and ok
    else:
        say("  this set has no DSpark drafter; both modes start with --dspark none.")
    if engram is not None and engram.is_file():
        say("  hashing the Engram (about a minute) ...")
        digest = sha256(engram)
        say(f"  Engram SHA-256: {digest}")
        if digest != spec["engram"][1]:
            say(f"  MISMATCH: this set's official SHA-256 is {spec['engram'][1]}.")
            say("  Re-download the matching Engram, or pass --accept-engram and rely on the smoke test;")
            say("  do not treat it as verified.")
            if not a.accept_engram:
                ok = False
    if not ok:
        say("NOT READY: the files above still need attention.")
        return 2
    if a.check_only:
        say("CHECK OK: all required files are present (the pack was not changed).")
        return 0
    if spec["engram_is_shard"] and engram is not None:
        engram_pack = link_into(engram, pack_model / f"{spec['prefix']}{spec['quant']}-{spec['split']:05d}-of-{spec['split']:05d}.gguf")
    if mm is not None:
        mm_pack = link_into(mm, pack_model / mm.name)
    if a.rebuild and pack.exists():
        shutil.rmtree(pack)
        say(f"  removed {pack} for --rebuild")
    if not (pack / "tokenizer" / "vocab.json").exists() or not (pack / "tensors.txt").exists():
        if pack.exists():
            if not a.rebuild:
                say(f"  {pack} exists but is incomplete; run again with --rebuild to replace it.")
                return 2
            shutil.rmtree(pack)
        names = [p.relative_to(pack_model).as_posix() for p in shards]
        if spec["engram_is_shard"]:
            names.append(engram_pack.name)
        cmd = [sys.executable, str(ROOT / "tools" / "dsv41" / "pack_gguf.py"), "--model", str(pack_model),
               "--shards", *names, "--engram", str(engram_pack), "--out", str(pack)]
        if meta is not None:
            cmd += ["--engram-meta", str(meta)]
        if mm_pack is not None:
            cmd += ["--mmproj", str(mm_pack)]
        if dspark is not None:
            cmd += ["--dspark-gguf", str(dspark), "--dspark-noise-token", "128799",
                    "--dspark-markov-rank", "256"]
        say("building the pack (no download; this reads the shards) ...")
        rc, text = run(cmd, 6 * 3600)
        if rc != 0:
            say("PACK FAILED")
            return 1
    else:
        say(f"  using the existing pack {pack}")
    if spec["profile"]:
        profile = PROFILES / spec["profile"]
        if profile.is_file() and not (pack / "expert-profile.bin").exists():
            shutil.copyfile(profile, pack / "expert-profile.bin")
            say(f"  copied the hot-expert profile {profile.name}")
    else:
        say("  no expert profile: the general 384-expert profile does not match this pruned 192-expert model.")
    say("checking every file the engine needs (--pack-info) ...")
    rc, text = run([str(exe), "--pack-info", "--pack", str(pack)], 600)
    if rc != 0 or "MISSING" in text:
        say("PACK-INCOMPLETE")
        return 1
    if not a.skip_smoke:
        say("running the 16-word smoke test (loads the model; several minutes) ...")
        cmd = [sys.executable, str(ROOT / "tools" / "dsv41" / "smoke.py"), "--exe", str(exe), "--pack", str(pack)]
        rc, text = run(cmd, 6000)
        if rc != 0:
            say("SMOKE FAILED: the files may be damaged or the Engram may not belong to these shards.")
            return 1
    else:
        say("smoke test skipped (--skip-smoke)")
    write_configs(pack, spec, dspark is not None, a.context, a.port)
    ready = {"set": a.set, "model": spec["model_name"], "quant": spec["quant"], "pack": str(pack),
             "engram": str(engram), "engram_sha256": sha256(engram),
             "dspark": str(dspark) if dspark else None,
             "profile": spec["profile"], "engine": str(exe),
             "engine_version": "0.1.49.1 local HIP gfx1100",
             "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    (ROOT / "rdna3" / "configs" / "dsv41-ready.json").write_text(
        json.dumps(ready, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    say("READY: use the two desktop shortcuts or START-DS41-GPU.bat / START-DS41-CPU.bat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
