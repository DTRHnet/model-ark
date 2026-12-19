#!/usr/bin/env python3
"""Model Ark — build a local archive of open AI model weights.

Cross-platform (Windows / macOS / Linux), Python 3.9+, standard library only.
Resumable (HTTP Range on .part files), rate-capped, SHA-256 verified against
Hugging Face LFS object ids, atomic rename into place. Safe to stop and
re-run at any time: finished files are skipped, partial files resume.

Examples:
    python model_ark.py --list
    python model_ark.py --root D:\\ai-models --tier A --dry-run
    python model_ark.py --root ~/ai-models --tier A --rate-mbps 25
    python model_ark.py --root /Volumes/Archive/ai-models --tier A,B,C

Gated models (licence click-through on Hugging Face) are skipped unless you
accept the licence on the model page and provide a token:
    HF_TOKEN=hf_... python model_ark.py --only FLUX.1-schnell
On Windows PowerShell:  $env:HF_TOKEN = "hf_..."; python model_ark.py ...
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.1.0"
LOCK = threading.Lock()
CHUNK = 1024 * 1024
CATDIR = {"reasoning": "llm"}  # reasoning models live with the LLMs

# Download the small, immediately-useful models first, then the rest by tier.
PRIORITY = [
    "bge-m3", "bge-reranker-v2-m3", "Qwen3-Embedding-0.6B", "Qwen3-Reranker-0.6B",
    "Whisper large-v3-turbo", "faster-whisper-large-v3", "Qwen3-8B Q4_K_M",
    "Qwen3-Coder-30B-A3B Q4_K_M", "Qwen3.8-27B UD-Q4_K_M", "gpt-oss-20b Q4_K_M",
    "Qwen3-VL-8B Q4_K_M", "Kokoro-82M", "Z-Image-Turbo",
]
# Repos that need a licence click-through before anonymous download works.
GATED = {"black-forest-labs/FLUX.1-schnell"}

EXCLUDE_PREFIX = ("original/", "metal/", "onnx/", "openvino/", "coreml/")
EXCLUDE_SUFFIX = (".h5", ".ot", ".msgpack", ".onnx", ".tflite", ".mlmodel")
EXCLUDE_NAME = ("flax_model", "tf_model", "rust_model", "openvino_model")


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Ark:
    def __init__(self, args):
        self.root = Path(args.root).expanduser()
        self.manifest_path = Path(args.manifest).expanduser()
        self.state_path = self.root / "manifests" / "download-state.json"
        self.log_path = self.root / "logs" / "model-ark.log"
        self.rate_bps = int(args.rate_mbps * 1_000_000)
        self.min_free = int(args.min_free_gb * 1_000_000_000)
        self.workers = max(1, args.workers)
        self.hf_token = os.environ.get("HF_TOKEN", "").strip()
        self.limiter = RateLimiter(self.rate_bps)
        self.state = {"models": {}, "updated": now()}

    # -- logging / state -------------------------------------------------
    def log(self, level, msg):
        line = f"{now()} {level} model-ark {msg}"
        print(line, flush=True)
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass

    def load_state(self):
        if self.state_path.exists():
            try:
                self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
            except Exception:
                pass

    def save_state(self):
        self.state["updated"] = now()
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.state, indent=1), encoding="utf-8")
        os.replace(tmp, self.state_path)

    def save(self):
        with LOCK:
            self.save_state()

    # -- Hugging Face ----------------------------------------------------
    def headers(self, extra=None):
        h = {"User-Agent": f"model-ark/{VERSION}"}
        if self.hf_token:
            h["Authorization"] = f"Bearer {self.hf_token}"
        if extra:
            h.update(extra)
        return h

    def hf_files(self, repo):
        url = f"https://huggingface.co/api/models/{repo}?blobs=true"
        req = urllib.request.Request(url, headers=self.headers())
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.load(r)
        out = []
        for s in data.get("siblings", []):
            out.append({
                "path": s["rfilename"],
                "size": s.get("size") or (s.get("lfs") or {}).get("size") or 0,
                "sha256": (s.get("lfs") or {}).get("oid"),
            })
        return data.get("sha"), out

    def download_file(self, repo, finfo, dest):
        """Returns (ok, bytes_on_disk, error). Resumes .part via Range."""
        part = dest.with_name(dest.name + ".part")
        dest.parent.mkdir(parents=True, exist_ok=True)
        have = part.stat().st_size if part.exists() else 0
        if finfo["size"] and have > finfo["size"]:
            part.unlink()
            have = 0
        url = (f"https://huggingface.co/{repo}/resolve/main/"
               f"{urllib.parse.quote(finfo['path'])}")
        headers = self.headers({"Range": f"bytes={have}-"} if have else None)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                if have and r.status != 206:
                    have = 0  # server ignored Range; restart cleanly
                with open(part, "ab" if have else "wb") as f:
                    while True:
                        b = r.read(CHUNK)
                        if not b:
                            break
                        f.write(b)
                        self.limiter.wait(len(b))
        except Exception as e:  # network, HTTP, disk — all retryable next pass
            return False, part.stat().st_size if part.exists() else 0, f"{type(e).__name__}: {e}"
        size = part.stat().st_size
        if finfo["size"] and size != finfo["size"]:
            return False, size, f"size mismatch {size} != {finfo['size']}"
        if finfo.get("sha256"):
            digest = sha256_file(part)
            if digest != finfo["sha256"]:
                os.replace(part, part.with_name(part.name + ".bad"))
                return False, size, f"sha256 mismatch {digest[:12]} != {finfo['sha256'][:12]}"
        os.replace(part, dest)
        return True, size, None

    # -- planning --------------------------------------------------------
    def dest_for(self, model, finfo):
        cat = CATDIR.get(model["category"], model["category"])
        return self.root / cat / slug(model["hf_repo"].split("/")[-1]) / Path(finfo["path"])

    def resolve(self, models):
        for model in models:
            name, repo = model["name"], model["hf_repo"]
            ms = self.state["models"].setdefault(name, {"status": "pending", "files": {}})
            ms.update({"repo": repo, "tier": model["tier"], "category": model["category"],
                       "size_gb_manifest": model["size_gb"]})
            if repo in GATED and not self.hf_token:
                if ms["status"] != "gated":
                    ms["status"] = "gated"
                    self.log("WARN", f"gated-pending skip {name} ({repo}): accept the licence "
                                     "on Hugging Face and set HF_TOKEN to include it")
                continue
            if ms.get("resolved"):
                continue
            try:
                rev, siblings = self.hf_files(repo)
                chosen = select_files(model, siblings)
            except Exception as e:
                ms["status"] = "failed"
                ms["error"] = f"resolve: {type(e).__name__}: {e}"
                self.log("ERROR", f"{name} resolve failed: {e}")
                continue
            ms["revision"] = rev
            ms["resolved"] = chosen
            ms["resolved_gb"] = round(sum(c["size"] for c in chosen) / 1e9, 2)
            self.log("INFO", f"{name} resolved {len(chosen)} files {ms['resolved_gb']}GB "
                             f"(manifest {model['size_gb']}GB) rev={str(rev)[:8]}")
        self.save()

    # -- downloading -----------------------------------------------------
    def model_done(self, name):
        ms = self.state["models"][name]
        return bool(ms.get("resolved")) and all(
            ms["files"].get(f["path"], {}).get("status") == "done" for f in ms["resolved"])

    def refresh_status(self, name):
        ms = self.state["models"][name]
        if ms["status"] == "gated":
            return
        if self.model_done(name):
            if ms["status"] != "done":
                ms["status"] = "done"
                ms["finished"] = now()
                self.log("INFO", f"{name} DONE -> {ms.get('dest')}")
        elif any(f.get("status") == "failed" for f in ms["files"].values()) and \
                not any(f.get("status") == "downloading" for f in ms["files"].values()):
            ms["status"] = "failed"
        else:
            ms["status"] = "downloading"

    def work(self, task):
        model, finfo = task
        name, repo = model["name"], model["hf_repo"]
        ms = self.state["models"][name]
        dest = self.dest_for(model, finfo)
        with LOCK:
            ms["dest"] = str(dest.parent)
            fs = ms["files"].setdefault(finfo["path"], {"status": "pending"})
            if fs["status"] == "done" and dest.exists():
                return
            fs["status"] = "downloading"
            fs["started"] = now()
            self.refresh_status(name)
            self.save_state()
        while shutil.disk_usage(self.root).free < self.min_free:
            self.log("ERROR", f"disk guard: free {shutil.disk_usage(self.root).free/1e9:.0f}GB "
                              f"< {self.min_free/1e9:.0f}GB floor, pausing 1h")
            time.sleep(3600)
        t0 = time.monotonic()
        ok, nbytes, err = self.download_file(repo, finfo, dest)
        dt = max(time.monotonic() - t0, 0.001)
        with LOCK:
            fs = ms["files"][finfo["path"]]
            if ok:
                fs.update({"status": "done", "bytes": nbytes, "sha256": finfo.get("sha256"),
                           "finished": now(), "mbps": round(nbytes / dt / 1e6, 1)})
                self.log("INFO", f"{name} file done {finfo['path']} {nbytes/1e9:.2f}GB "
                                 f"{nbytes/dt/1e6:.1f}MB/s")
            else:
                fs.update({"status": "failed", "bytes": nbytes, "error": err,
                           "attempts": fs.get("attempts", 0) + 1})
                self.log("ERROR", f"{name} file failed {finfo['path']}: {err}")
            self.refresh_status(name)
            self.save_state()

    def run(self, models):
        self.root.mkdir(parents=True, exist_ok=True)
        self.load_state()
        self.log("INFO", f"start models={len(models)} root={self.root} "
                         f"rate_cap={self.rate_bps//1_000_000}MB/s workers={self.workers}")
        self.resolve(models)
        while True:
            tasks = []
            for model in models:
                ms = self.state["models"][model["name"]]
                if ms["status"] in ("gated", "done") or not ms.get("resolved"):
                    continue
                for finfo in ms["resolved"]:
                    fs = ms["files"].get(finfo["path"], {})
                    if fs.get("status") == "done" and self.dest_for(model, finfo).exists():
                        continue
                    tasks.append((model, finfo))
            if not tasks:
                self.log("INFO", "all selected models done or gated; exiting")
                return 0
            self.log("INFO", f"pass: {len(tasks)} files pending")
            with ThreadPoolExecutor(max_workers=self.workers) as ex:
                list(ex.map(self.work, tasks))
            failed = [n for n, m in self.state["models"].items() if m["status"] == "failed"]
            if not failed:
                self.log("INFO", "all selected models done or gated; exiting")
                return 0
            self.log("WARN", f"retry pass for failed: {failed}; sleeping 300s")
            time.sleep(300)


def slug(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def is_dupe(path):
    p = path.lower()
    return (p.startswith(EXCLUDE_PREFIX) or p.endswith(EXCLUDE_SUFFIX)
            or any(x in Path(p).name for x in EXCLUDE_NAME))


def select_files(model, siblings):
    """Pick the files the manifest intends, skipping duplicate formats."""
    desc = model["files"]
    paths = [s["path"] for s in siblings]
    by_path = {s["path"]: s for s in siblings}
    chosen = []

    def add(p):
        if p in by_path and p not in chosen:
            chosen.append(p)

    if model["hf_repo"] == "openai/gpt-oss-120b":
        for p in paths:
            if re.match(r"model-\d+-of-\d+\.safetensors$", p) or (
                    "/" not in p and not p.endswith((".safetensors", ".bin"))):
                add(p)
        return [by_path[p] for p in chosen if not is_dupe(p)]
    if model["hf_repo"] == "openai/whisper-large-v3":
        for p in paths:
            if p == "model.safetensors" or ("/" not in p and not p.endswith((".safetensors", ".bin", ".h5"))):
                add(p)
        return [by_path[p] for p in chosen if not is_dupe(p)]

    m = re.search(r"\b(UD-[A-Z0-9_]+)\b.*shards", desc)  # shard-pattern quants
    if m:
        for p in paths:
            if m.group(1) in p and p.endswith(".gguf"):
                add(p)
    m2 = re.search(r"([\w.\-]+\.(?:gguf|safetensors))", desc)  # exact named file
    if m2 and not chosen:
        for p in paths:
            if Path(p).name == m2.group(1):
                add(p)
    if "mmproj" in desc:  # vision projector companion
        cands = [p for p in paths if "mmproj" in Path(p).name.lower() and p.endswith(".gguf")]
        pref = [p for p in cands if "Q8" in p] or [p for p in cands if "F16" in p] or cands
        if pref:
            add(sorted(pref)[0])
    if chosen:
        for p in ("README.md", "LICENSE", "LICENSE.md"):
            add(p)
        return [by_path[p] for p in chosen]

    safetensor_dirs = {str(Path(p).parent) for p in paths if p.endswith(".safetensors")}
    for p in paths:
        if is_dupe(p):
            continue
        base = Path(p).name
        if base.startswith("pytorch_model") and base.endswith(".bin") \
                and str(Path(p).parent) in safetensor_dirs:
            continue  # safetensors twin exists
        add(p)
    return [by_path[p] for p in chosen]


class RateLimiter:
    def __init__(self, bps):
        self.bps = bps
        self.window_start = time.monotonic()
        self.window_bytes = 0
        self.lock = threading.Lock()

    def wait(self, n):
        if not self.bps:
            return
        with self.lock:
            self.window_bytes += n
            elapsed = time.monotonic() - self.window_start
            expected = self.window_bytes / self.bps
            delay = expected - elapsed
            if elapsed > 10:
                self.window_start = time.monotonic()
                self.window_bytes = 0
                delay = 0
        if delay > 0:
            time.sleep(min(delay, 5))


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        prog="model-ark",
        description="Download a curated archive of open AI model weights (resumable, verified).")
    p.add_argument("--root", default=os.environ.get("AI_MODELS_ROOT", "~/ai-models"),
                   help="archive folder (default: ~/ai-models or $AI_MODELS_ROOT)")
    p.add_argument("--manifest", default=str(Path(__file__).with_name("manifest.json")),
                   help="manifest JSON (default: manifest.json beside this script)")
    p.add_argument("--tier", default="A,B,C",
                   help="comma-separated tiers to fetch: A (everyday), B (bigger), C (archive giants)")
    p.add_argument("--category", default="",
                   help="comma-separated categories, e.g. llm,audio,embeddings")
    p.add_argument("--only", default="",
                   help="comma-separated model-name substrings, e.g. Whisper,Kokoro")
    p.add_argument("--rate-mbps", type=float, default=float(os.environ.get("AI_MODELS_RATE_MBPS", "25")),
                   help="download cap in MB/s, 0 = unlimited (default 25)")
    p.add_argument("--workers", type=int, default=2, help="parallel files (default 2)")
    p.add_argument("--min-free-gb", type=float,
                   default=float(os.environ.get("AI_MODELS_MIN_FREE_GB", "50")),
                   help="pause if free disk drops below this many GB (default 50)")
    p.add_argument("--list", action="store_true", help="list selected models and exit")
    p.add_argument("--dry-run", "--resolve-only", action="store_true", dest="dry_run",
                   help="resolve real file lists/sizes from Hugging Face, download nothing")
    p.add_argument("--version", action="version", version=f"model-ark {VERSION}")
    return p.parse_args(argv)


def select_models(manifest, args):
    tiers = {t.strip().upper() for t in args.tier.split(",") if t.strip()}
    cats = {c.strip().lower() for c in args.category.split(",") if c.strip()}
    only = [o.strip().lower() for o in args.only.split(",") if o.strip()]
    models = [m for m in manifest["models"]
              if m["tier"] in tiers
              and (not cats or m["category"].lower() in cats)
              and (not only or any(o in m["name"].lower() for o in only))]
    order = {n: i for i, n in enumerate(PRIORITY)}
    tier_rank = {"A": 0, "B": 1, "C": 2}
    models.sort(key=lambda m: (order.get(m["name"], 100), tier_rank[m["tier"]]))
    return models


def main(argv=None):
    args = parse_args(argv)
    manifest = json.loads(Path(args.manifest).expanduser().read_text(encoding="utf-8"))
    models = select_models(manifest, args)
    total = sum(m["size_gb"] for m in models)
    if args.list:
        for m in models:
            print(f"[{m['tier']}] {m['category']:<11} {m['size_gb']:>8.2f} GB  "
                  f"{m['name']}  ({m['hf_repo']}, {m['licence']})")
        print(f"\n{len(models)} models, ~{total:,.1f} GB selected. "
              f"Full archive: {manifest['total_gb']:,.1f} GB in a "
              f"{manifest['budget_gb']:,} GB budget.")
        return 0
    if not models:
        print("No models match that selection. Try --list.", file=sys.stderr)
        return 2
    ark = Ark(args)
    if args.dry_run:
        ark.root.mkdir(parents=True, exist_ok=True)
        ark.load_state()
        ark.resolve(models)
        resolved = sum(ark.state["models"][m["name"]].get("resolved_gb", 0) for m in models)
        free = shutil.disk_usage(ark.root).free / 1e9
        ark.log("INFO", f"dry-run: {len(models)} models resolve to {resolved:.1f}GB; "
                        f"{free:.0f}GB free at {ark.root}")
        return 0
    try:
        return ark.run(models)
    except KeyboardInterrupt:
        ark.log("WARN", "interrupted — re-run to resume where it left off")
        return 130


if __name__ == "__main__":
    sys.exit(main())
