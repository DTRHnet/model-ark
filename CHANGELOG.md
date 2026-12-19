# Changelog

## 1.1.0 — 2026-12-18
- Dashboard UI (`model_ark_ui.py`): pretty local web UI, stdlib only,
  double-click launchers for Windows/macOS/Linux, start/stop, live
  progress, disk space, per-model status and log — no command line.

## 1.0.0 — 2026-12-18
- First public release: cross-platform (Windows/macOS/Linux) resumable,
  SHA-256-verified downloader, standard library only.
- Curated manifest: 35 open models, ~2.75 TB across three tiers
  (A everyday ~131 GB, B bigger ~777 GB, C archive giants ~1.85 TB).
- `--list`, `--dry-run`, tier/category/name selection, rate cap,
  disk-space guard, gated-model handling via `HF_TOKEN`.
- Service examples for systemd, launchd and Windows Task Scheduler.
