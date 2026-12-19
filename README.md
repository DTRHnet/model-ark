# 🛶 Model Ark

<p align="center">
  <img src="docs/images/hero.webp" alt="Model Ark — a wooden ark carrying open AI models across rough seas toward clear skies" width="900">
</p>

**An ark for open weights.** One small, dependency-free script that downloads a
curated, licence-checked archive of open AI models — LLMs, code, vision, OCR,
speech, embeddings, rerankers, image and video generation — onto a drive you
own, verified byte-for-byte, resumable forever.

[![CI](https://github.com/DTRHnet/model-ark/actions/workflows/ci.yml/badge.svg)](https://github.com/DTRHnet/model-ark/actions/workflows/ci.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![Dependencies](https://img.shields.io/badge/dependencies-none-success)
![Licence](https://img.shields.io/badge/licence-MIT-green)

Models get renamed, re-licensed, gated, or quietly deleted. Bandwidth gets
expensive, and the best open model of the year is useless if you can't fetch it
when you need it. Model Ark is the boring, reliable answer: decide once what
is worth keeping, download it once, verify it, and keep it.

## What you get

- **35 models, ~2.75 TB** in a 3 TB budget, split into three tiers so you can
  start small (Tier A is ~131 GB and covers everyday local AI).
- **Windows, macOS and Linux.** Pure Python 3.9+ standard library — no pip
  installs, no virtualenv, no compiler.
- **Resumable and verified.** Partial files resume with HTTP Range; every file
  is SHA-256 checked against Hugging Face's LFS object id before it is moved
  into place. Kill it, reboot, lose power — re-run and it picks up.
- **Polite by default.** 25 MB/s cap (configurable), 2 parallel files, and a
  disk-space guard that pauses instead of filling your drive.
- **Honest about licences.** Every model in the manifest carries its licence.
  Gated models are skipped until you accept their terms yourself.

## Quick start — dashboard, no command line

You need Python 3.9 or newer — that's the only requirement, there is
nothing else to install (no pip, no dependencies). If you don't have it,
get it from [python.org/downloads](https://www.python.org/downloads/)
(on Windows, tick **"Add python.exe to PATH"** during setup).

1. **Download Model Ark** — no git needed:
   [model-ark.zip](https://github.com/DTRHnet/model-ark/archive/refs/heads/main.zip),
   then unzip it anywhere (a short path like `C:\model-ark` is best on
   Windows).
2. **Double-click the launcher** for your system — it opens a pretty
   local dashboard in your browser (127.0.0.1 only, nothing leaves your
   machine):
   - **Windows:** `Model Ark.bat`
   - **macOS:** `Model Ark.command` (first time: right-click → Open)
   - **Linux:** `./model-ark-ui.sh`
3. Pick the archive folder and tier, press **Start download**, and watch
   progress, free disk space, per-model status and the log live. **Stop**
   is safe at any time; starting again resumes.

If the dashboard's port is busy it picks a free one automatically and
opens the right address. Prefer a terminal? The CLI below does the same
job with more options.

## Command line

Clone, look, then download:

```bash
git clone https://github.com/DTRHnet/model-ark.git
cd model-ark
python3 model_ark.py --list                 # what's in the Ark?
python3 model_ark.py --tier A --dry-run     # resolve real sizes, download nothing
python3 model_ark.py --tier A               # fetch Tier A into ~/ai-models
```

Windows (PowerShell or cmd) is the same, with `python` and a drive letter:

```powershell
git clone https://github.com/DTRHnet/model-ark.git
cd model-ark
python model_ark.py --list
python model_ark.py --root D:\ai-models --tier A --dry-run
python model_ark.py --root D:\ai-models --tier A
```

macOS, pointing at an external drive:

```bash
python3 model_ark.py --root /Volumes/Archive/ai-models --tier A,B
```

Useful flags:

| Flag | Meaning |
|---|---|
| `--root PATH` | Archive folder (default `~/ai-models`, or `$AI_MODELS_ROOT`) |
| `--tier A,B,C` | Which tiers to fetch (default: all) |
| `--category llm,audio` | Only these categories |
| `--only Whisper,Kokoro` | Only models whose name contains these |
| `--rate-mbps 25` | Download cap in MB/s (`0` = unlimited) |
| `--workers 2` | Parallel file downloads |
| `--min-free-gb 50` | Pause if free disk drops below this |
| `--dry-run` | Resolve file lists/sizes from Hugging Face, download nothing |
| `--list` | Print the selection and exit |

Gated models (currently FLUX.1-schnell) need you to accept the licence on
Hugging Face first, then provide a token:

```bash
HF_TOKEN=hf_... python3 model_ark.py --only FLUX
```

```powershell
$env:HF_TOKEN = "hf_..."; python model_ark.py --only FLUX
```

## Sizing expectations

Sizes below are selected-file estimates measured from the Hugging Face API at
curation time (GB = 10⁹ bytes). The downloader resolves the live file list
before downloading and `--dry-run` reports the real total for your selection —
trust that number over this table if they differ.

| Tier | Models | Size | What it's for |
|---|---:|---:|---|
| **A — Everyday** | 17 | ~131 GB | Models you can actually run today on a desktop, small CPU, or phone-class hardware. Start here. |
| **B — Bigger** | 15 | ~777 GB | Stronger models for a good GPU / lots of RAM, plus a few full-precision archives. |
| **C — Giants** | 3 | ~1,846 GB | Flagship open models archived for future/server hardware. You are preserving these, not running them on a laptop. |
| **Total** | **35** | **~2,755 GB** | Fits a 3 TB budget with ~246 GB headroom. One gated model (~34 GB) is included in the total and skipped until you accept its licence. |

Practical guidance:

- **Tier A alone** fits comfortably on a 256 GB drive and is the sensible
  first run. At the default 25 MB/s cap it takes roughly **1.5 hours**;
  uncapped on a fast connection, far less.
- **A + B** (~908 GB) wants a 1 TB+ drive and roughly **10 hours** at the cap.
- **Everything** (~2.75 TB) wants a 3 TB+ drive (a 4 TB drive is the
  comfortable choice) and roughly **31 hours** at the default cap. It is
  designed to run unattended for days — see *Running it as a service*.
- Keep the `--min-free-gb` guard (default 50 GB) below your real headroom;
  the downloader pauses rather than filling the disk.
- Filesystem: use NTFS (Windows), APFS (macOS), or ext4/btrfs (Linux).
  **Do not use FAT32** — single model files exceed its 4 GB limit. exFAT works
  but has no journaling; prefer the native filesystem for an archive.
- On Windows, keep `--root` short (e.g. `D:\ai-models`) to stay clear of
  legacy path-length limits in other tools that will read the archive.

## Why these models?

The manifest was curated against five rules, in this order:

1. **Licence first.** Prefer Apache-2.0 / MIT weights you can use commercially
   without asking anyone. 32 of 35 models are Apache-2.0 or MIT; the
   exceptions (CC-BY-4.0 attribution, one OpenRAIL++ with use restrictions,
   one gated Apache-2.0) are labelled in the manifest so there are no
   surprises later.
2. **Coverage over duplication.** One strong pick per job — general LLM,
   reasoning, code, vision, OCR, speech-to-text, text-to-speech, embeddings,
   reranking, image generation, video — rather than five near-identical
   chat models. Diversity of model families (Qwen, OpenAI, Google, Meta,
   Mistral, DeepSeek, GLM, NVIDIA, Baidu, BAAI…) is deliberate insurance
   against any one lab changing direction.
3. **Runnable today, archivable tomorrow.** Tier A is quantized (mostly GGUF
   Q4/Q5) so it runs on hardware people own. Tiers B and C progressively trade
   runnability for preservation: full-precision flagships are archived because
   they are exactly the weights most likely to disappear or be re-licensed.
4. **Small models earn their place.** Embedders, rerankers, Whisper and Kokoro
   are tiny next to an LLM and are the pieces local-AI systems actually call
   all day. They download first.
5. **No duplicate formats.** The downloader skips ONNX/CoreML/OpenVINO/TF
   twins and `pytorch_model.bin` files that duplicate safetensors, so the
   archive stores each weight once.

Disagree with a pick? The manifest is plain JSON — edit `manifest.json`, or
pass your own with `--manifest`. Pull requests with better picks (and licence
evidence) are welcome.

## The cargo


### Tier A

| Model | Category | Size | Licence | Why it's in the Ark | Runs on |
|---|---|---:|---|---|---|
| [Qwen3-8B Q4_K_M](https://huggingface.co/unsloth/Qwen3-8B-GGUF) | llm | 5.03 GB | Apache-2.0 | Fast general local assistant; daily-driver candidate | small CPU (slow) / desktop / phone-class |
| [Qwen3.8-27B UD-Q4_K_M](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF) | llm | 16.56 GB | Apache-2.0 | Best one-GPU-class open model Dec 2026; multimodal, long context | 32 GB-class RAM |
| [gpt-oss-20b Q4_K_M](https://huggingface.co/unsloth/gpt-oss-20b-GGUF) | reasoning | 11.62 GB | Apache-2.0 | OpenAI reasoning model, tool use, fits 16 GB class | desktop |
| [Qwen3-Coder-30B-A3B Q4_K_M](https://huggingface.co/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF) | code | 18.56 GB | Apache-2.0 | Agentic coding for agentic software work, MoE fast | desktop |
| [Qwen3-VL-8B Q4_K_M](https://huggingface.co/unsloth/Qwen3-VL-8B-Instruct-GGUF) | vision | 5.03 GB | Apache-2.0 | Screenshot/document understanding for QA and document ingestion | desktop |
| [Unlimited-OCR](https://huggingface.co/baidu/Unlimited-OCR) | vision | 13.45 GB | MIT | Dedicated document OCR/extraction for docs and receipts | desktop |
| [Whisper large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) | audio | 1.62 GB | MIT | Fast ASR for voice notes/calls transcription | small CPU / desktop / phone |
| [faster-whisper-large-v3](https://huggingface.co/Systran/faster-whisper-large-v3) | audio | 3.09 GB | MIT | CPU-efficient Whisper runtime format for CPU runtimes | small CPU |
| [Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) | audio | 5.73 GB | CC-BY-4.0 | Very fast English ASR alternative; attribution required | desktop |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | audio | 0.36 GB | Apache-2.0 | Tiny quality TTS for assistant voice experiments | small CPU / phone |
| [bge-m3](https://huggingface.co/BAAI/bge-m3) | embeddings | 4.59 GB | MIT | Multilingual dense+sparse embeddings for local semantic search | small CPU / desktop |
| [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) | embeddings | 1.21 GB | Apache-2.0 | Small modern embedder, cheap to run everywhere | small CPU |
| [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | embeddings | 0.98 GB | Apache-2.0 | Ubiquitous baseline embedder, compatibility reference | Anywhere |
| [bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) | rerankers | 2.29 GB | Apache-2.0 | Multilingual reranker to lift retrieval quality | small CPU / desktop |
| [Qwen3-Reranker-0.6B](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) | rerankers | 1.21 GB | Apache-2.0 | Small LLM reranker paired with Qwen embeddings | small CPU / desktop |
| [Z-Image-Turbo](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) | image-gen | 32.90 GB | Apache-2.0 | Fast FLUX-class image gen, commercially clean licence | consumer GPU, quantized |
| [SDXL base 1.0 single-file](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) | image-gen | 6.94 GB | OpenRAIL++ (use restrictions) | Huge LoRA/tooling ecosystem; check RAIL terms for products | consumer GPU |

### Tier B

| Model | Category | Size | Licence | Why it's in the Ark | Runs on |
|---|---|---:|---|---|---|
| [Qwen4-35B-A3B UD-Q4_K_M](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) | llm | 35.18 GB | Apache-2.0 | Newest open Qwen (Dec 2026), native image input, 1M context claim | 64 GB-class RAM |
| [Gemma 4 31B it Q5_K_M](https://huggingface.co/unsloth/gemma-4-31B-it-GGUF) | llm | 21.66 GB | Apache-2.0 (per HF card) | Google family diversity; strong small-dense quality | desktop |
| [Muse Glimmer 30B UD-Q5_K_XL + mmproj](https://huggingface.co/unsloth/Muse-Glimmer-30B-GGUF) | vision | 23.84 GB | Apache-2.0 | Meta's new open line, vision; diversification from Qwen | desktop |
| [Qwen3-VL-32B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-32B-Instruct) | vision | 66.73 GB | Apache-2.0 | Serious document/screen VLM for document QA | future GPU / CPU (slow) |
| [Qwen3-Coder-Next](https://huggingface.co/Qwen/Qwen3-Coder-Next) | code | 159.38 GB | Apache-2.0 | 2026 agentic coder successor; archive full precision | Archive / future GPU |
| [Mistral Small 4 119B UD-Q4_K_M](https://huggingface.co/unsloth/Mistral-Small-4-119B-2603-GGUF) | llm | 73.77 GB | Apache-2.0 | European Apache MoE, efficient active params | Big RAM / future GPU |
| [GLM-5.3-Flash UD-IQ4_XS](https://huggingface.co/unsloth/GLM-5.3-Flash-GGUF) | llm | 156.83 GB | MIT | Agent/coding budget flagship, MIT | Archive / future GPU |
| [gpt-oss-120b safetensors](https://huggingface.co/openai/gpt-oss-120b) | reasoning | 65.25 GB | Apache-2.0 | Large reasoning model, single-GPU class in MXFP4 | Future GPU |
| [Qwen3-Embedding-8B](https://huggingface.co/Qwen/Qwen3-Embedding-8B) | embeddings | 15.15 GB | Apache-2.0 | Top-tier embedder for a corpus quality jump | desktop |
| [Qwen3-Reranker-8B](https://huggingface.co/Qwen/Qwen3-Reranker-8B) | rerankers | 16.39 GB | Apache-2.0 | Best reranking for briefs; pairs with 8B embedder | desktop / GPU |
| [Qwen-Image](https://huggingface.co/Qwen/Qwen-Image) | image-gen | 57.70 GB | Apache-2.0 | Best text rendering in images — marketing assets | Future GPU |
| [FLUX.1-schnell (selected)](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | image-gen | 33.89 GB | Apache-2.0; GATED auto (click-through) | Commercially usable FLUX; gated download | Future GPU |
| [Wan2.2-TI2V-5B](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B) | image-gen | 34.20 GB | Apache-2.0 | Open text/image-to-video for product clips | Future GPU |
| [Chatterbox](https://huggingface.co/ResembleAI/chatterbox) | audio | 13.87 GB | MIT | Expressive TTS/voice cloning, commercial-clean | desktop |
| [Whisper large-v3 safetensors](https://huggingface.co/openai/whisper-large-v3) | audio | 3.09 GB | Apache-2.0 | Reference-quality ASR weights | desktop |

### Tier C

| Model | Category | Size | Licence | Why it's in the Ark | Runs on |
|---|---|---:|---|---|---|
| [DeepSeek-V4-Pro](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro) | llm | 864.74 GB | MIT | 1.6T MoE flagship, MIT, 1M context — archive centrepiece | future/server hardware |
| [DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash) | llm | 510.31 GB | MIT | Best MIT multimodal model Dec 2026 per rankings | future/server hardware |
| [Qwen3-VL-235B-A22B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-235B-A22B-Instruct) | vision | 471.35 GB | Apache-2.0 | Flagship open VLM for document/screen intelligence | future/server hardware |
## Archive layout

```
ai-models/
  llm/          Qwen3-8B-GGUF/  gpt-oss-20b-GGUF/  ...
  code/         Qwen3-Coder-30B-A3B-Instruct-GGUF/  ...
  vision/       Qwen3-VL-8B-Instruct-GGUF/  Unlimited-OCR/  ...
  audio/        whisper-large-v3-turbo/  Kokoro-82M/  ...
  embeddings/   bge-m3/  Qwen3-Embedding-0.6B/  ...
  rerankers/    bge-reranker-v2-m3/  ...
  image-gen/    Z-Image-Turbo/  Qwen-Image/  ...
  manifests/    download-state.json   (progress; safe to inspect)
  logs/         model-ark.log
```

Progress lives in `manifests/download-state.json`. Deleting a downloaded file
and re-running re-fetches just that file; deleting the state file makes the
downloader re-resolve everything (existing verified files are re-checked by
size and kept).

## Running it as a service

The downloader is safe to run unattended and to restart at any time, which
makes it a good fit for a background service. Ready-to-edit examples are in
[`examples/`](examples/):

- **Linux (systemd user service):** `examples/model-ark.service`
- **macOS (launchd):** `examples/com.modelark.plist`
- **Windows (Task Scheduler):** `examples/windows-task-scheduler.md`

Or simply run it in a terminal / `tmux` / `screen` session and check
`logs/model-ark.log`. Re-running after completion is a no-op that verifies
everything is present.

## Safety and honesty notes

- Downloads come only from `huggingface.co` over HTTPS, and files are
  SHA-256-verified before being moved into place. A mismatch is quarantined
  as `.bad`, never silently kept.
- This repository's MIT licence covers **the downloader and manifest only**.
  Each model remains under its own licence (see the table) — check the model
  card before commercial use, especially the labelled exceptions.
- Model sizes, names and availability change. `--dry-run` is the source of
  truth for what will actually be fetched today.
- Respect Hugging Face's terms and your connection: the default rate cap
  exists so an archive run doesn't saturate a household link for a day.

## Topics

`ai-models` · `open-weights` · `model-archive` · `hugging-face` · `llm` ·
`gguf` · `local-ai` · `downloader` · `windows` · `macos` · `linux` · `python`

## Licence

MIT — see [LICENSE](LICENSE). Model weights are not included in this
repository and remain under their respective licences.
