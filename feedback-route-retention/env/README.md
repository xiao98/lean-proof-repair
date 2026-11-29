# Local setup

Run these commands from the `feedback-route-retention` directory. The CPU smoke run requires Python 3 and Lean 4.19.0.

```bash
LEAN_BIN="$(./env/setup_lean.sh)" && export LEAN_BIN
"$LEAN_BIN" --version
python3 smoke.py
```

The installer prints the absolute path to Lean. It reuses a matching executable set in `LEAN_BIN`, in the installer cache, or on `PATH`. On Linux x86_64 it can also download the pinned Lean release from GitHub, verify its SHA-256 digest, and extract it under `${XDG_CACHE_HOME:-$HOME/.cache}/feedback-route-retention`. This path requires `curl`, `tar`, `zstd`, and `sha256sum`. The project includes a `lean-toolchain` pin for existing elan users.

To use a pre-downloaded Linux x86_64 release archive:

```bash
LEAN_ARCHIVE=/absolute/path/to/lean-4.19.0-linux.tar.zst ./env/setup_lean.sh
```

To check and use a local installation:

```bash
LEAN_BIN=/absolute/path/to/lean ./env/setup_lean.sh
```

For a hosted CPU runtime, [open the smoke notebook in Colab](https://colab.research.google.com/github/xiao98/lean-proof-repair/blob/main/feedback-route-retention/colab/smoke.ipynb).

If PyTorch and Transformers from [the training requirements](../training/requirements.txt) are installed, run `python3 env/tiny_hf_smoke.py` with the same LEAN_BIN. It creates a tiny random checkpoint locally, executes two optimizer steps per arm through the actual train/coach path and checks saved weights. Its outputs serve only as an installation test.
