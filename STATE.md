# STATE
- Phase: 1 (thin working version)
- Done: Phase 0 (Kartik: PASS WITH GAPS, gap G1); memory engine, audit log and API; dashboard (7 pages); demo launcher; power-aware long-run launcher; held-out generator code
- Running: Arjun (data), Veda (training and evaluation code)
- Next: integrate the smoke version; Kartik reviews Phase 1; launch the full data build, then `python -m smritikavach.heldout.build`; leakage, shortcut test, freeze
- Watch: laptop must be on mains power for long runs and latency tests; one heavy job at a time
- Resume: `cd SmritiKavach && . scripts/env.sh`, then continue with "Next"
- Git: local commits only, by Janani; no push, no history rewriting

## Hardware (tier B)
Apple M5 MacBook Air (Mac17,3), 10 cores (4+6), 16 GB RAM, integrated GPU via MPS (shared memory), 186 GB free, arm64 Python 3.12.14, torch 2.16.0 with MPS available.
