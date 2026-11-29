"""Check a training update with a locally initialized model; no pretrained weights."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    import torch
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast

    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, HF_HUB_OFFLINE="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    env["LEAN_BIN"] = subprocess.check_output(["bash", "env/setup_lean.sh"], cwd=root, env=env, text=True).strip()
    torch.manual_seed(17)
    source = subprocess.check_output([sys.executable, "experiment/prepare.py"], cwd=root, env=env, text=True)
    example = json.loads(source.splitlines()[0])
    tokens = ["[UNK]", "[EOS]", "[PAD]"]
    split = Whitespace()
    corpus = " ".join([example["prompt"], example["feedback_a"], example["feedback_b"],
                      "The last proof was accepted by Lean. The last response did not meet the tactic-output format of this exercise. Proof-strategy feedback:"])
    vocab = tokens + sorted({s for s, _ in split.pre_tokenize_str(corpus)})
    engine = Tokenizer(WordLevel({s: i for i, s in enumerate(vocab)}, unk_token=tokens[0]))
    engine.pre_tokenizer = split
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=engine, unk_token=tokens[0],
                                        eos_token=tokens[1], pad_token=tokens[2])
    model = GPT2LMHeadModel(GPT2Config(vocab_size=len(vocab), n_positions=256, n_embd=32,
                             n_layer=1, n_head=2, eos_token_id=1, bos_token_id=1, pad_token_id=2))
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        checkpoint = directory / "init"
        model.save_pretrained(checkpoint)
        tokenizer.save_pretrained(checkpoint)
        data = directory / "rows.jsonl"
        data.write_text(json.dumps(example) + "\n")
        for arm in ("A", "B", "balanced"):
            out = directory / arm
            subprocess.run([sys.executable, "training/train_fd.py", "--data", str(data),
                            "--seed", "17", "--epochs", "2", "--arm", arm, "--model", str(checkpoint),
                            "--max-new-tokens", "3", "--ema-interval", "1", "--top-k", "5",
                            "--feedback-command", "python3 experiment/coach.py", "--output", str(out)],
                           cwd=root, env=env, check=True)
            assert json.loads((out / "manifest.json").read_text())["status"] == "complete"
            records = [json.loads(line) for line in (out / "rollouts.jsonl").read_text().splitlines()]
            expected = {"A", "B"} if arm == "balanced" else {arm}
            assert len(records) == 2 and {r["feedback"] for r in records} == expected
            assert all(r["grad_norm"] > 0 and r["completion_ids"] for r in records)
            trained = GPT2LMHeadModel.from_pretrained(out / "student", local_files_only=True)
            assert any(not torch.equal(p, q) for p, q in zip(model.parameters(), trained.parameters()))
    print("Synthetic training integration passed: three matched arms, two actual updates each.")


if __name__ == "__main__":
    main()
