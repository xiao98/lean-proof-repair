#!/usr/bin/env bash
# Pinned public binaries for the CPU experiment, Linux x86_64. Downloads stay in the chosen directory.
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "$0")" && pwd)
tools_dir=${1:-"$project_dir/.tools"}
mkdir -p "$tools_dir"
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
  echo 'Use Linux x86_64, including a Colab CPU runtime or Windows WSL2 x86_64.' >&2
  exit 2
fi
for tool in curl sha256sum tar zstd; do
  command -v "$tool" >/dev/null || { echo "Missing command: $tool" >&2; exit 2; }
done
fetch() {
  local name=$1 expected=$2 url=$3 dest="$tools_dir/$1"
  if [[ -f $dest ]] && [[ $(sha256sum "$dest" | cut -d' ' -f1) == "$expected" ]]; then return; fi
  local temp
  temp=$(mktemp "$tools_dir/$name.XXXXXX")
  if ! curl --fail --location --retry 3 --connect-timeout 20 --output "$temp" "$url"; then rm -f "$temp"; return 1; fi
  if [[ $(sha256sum "$temp" | cut -d' ' -f1) != "$expected" ]]; then
    echo "Checksum mismatch for $name" >&2; rm -f "$temp"; return 1
  fi
  mv -- "$temp" "$dest"
}
fetch lean.tar.zst 6fe3ce97a58f44e2b3567d455b994eacec5bfe9ae7774f2a573444480ba813fe 'https://github.com/leanprover/lean4/releases/download/v4.19.0/lean-4.19.0-linux.tar.zst'
fetch llama.tar.gz 775a9b6a29b7c35b93dd8dd6235ef720067cc6511e28aeaab4054aad3747fe03 'https://github.com/ggml-org/llama.cpp/releases/download/b12782/llama-b12782-bin-ubuntu-x64.tar.gz'
fetch kimina-1.7b-q4.gguf 4f0b629850d8168e6c3c1ce2cb604a515db4bc5d35d8399c06f91797825b0802 'https://huggingface.co/mradermacher/Kimina-Prover-Distill-1.7B-GGUF/resolve/dc9f900692b2ab8a76914fb560d54c7d2fd9a27d/Kimina-Prover-Distill-1.7B.Q4_K_M.gguf'
tar --zstd -xf "$tools_dir/lean.tar.zst" -C "$tools_dir"
mkdir -p "$tools_dir/llama"
tar -xzf "$tools_dir/llama.tar.gz" -C "$tools_dir/llama" --strip-components=1
"$tools_dir/lean-4.19.0-linux/bin/lean" --version
"$tools_dir/llama/llama-server" --version
