# Lean 证明失败后，报错帮助选路还是续写？

这是一份已经运行的配对试点。`REPORT_ZH.md` 记录测量结果，`PROTOCOL.md` 给出研究设计，`results/` 保存逐次模型输出和 Lean 回执。原始生成、替代动作和配对索引均可追溯。

## 研究设计

同一份失败现场可以回到三个位置。`root` 是整题开始处，`branch` 是受控题中选择析取分支之前的位置，`last` 是最新合法状态。自然轨迹的 `branch` 取上一个不同的合法状态，未必对应一个语义分叉。选择器受解码约束，只能返回一个选项字母；执行器接收该位置、合法前缀及最初失败的命令，生成剩余证明。两者各自可见或不可见详细错误，构成四个处理组合。不可见时仍知道失败，且有通常的 proof state。

设 `R0` 和 `R1` 为两种反馈可见性下选出的位置，`Y[a,d]` 为在位置 `a`、执行反馈开关 `d` 下的一次真实 Lean 验证结果。每条记录按 `S[r,d] = Y[Rr,d]` 取值。六条强制位置续写是测量反事实所付出的成本。评分只使用选择器实际选中位置的一条续写。三次解码重复分别评分，每个单元格总计 144 个配对观测。

聊天模板预填空的闭合思考段。主实验的上限是 1 个路由输出 token、48 个续写输出 token、每次决策至多 1 次正式验收。输入 token 随位置而变，详细诊断与遮盖诊断的配对输入长度相等。项目另测了三个固定位置、无历史从零重试、选项字母/排列扰动和公开教材习题上的模型自产失败。

## 从原始记录重算

进入本目录，使用 Python 3.11 或更高版本。下面的汇总命令只用标准库，无需 GPU、模型权重或 API 密钥。`results/analysis_*/` 是随包交付的已结算版本。

```bash
python analyze.py --run results/controlled --episodes data/episodes.jsonl \
  --supplement results/supplement --out reproduced/controlled
python -m unittest discover -s tests
```

如果 `results/discovery/eligible.jsonl` 非空，下面的命令重算自然失败子集。`discovery.jsonl` 同时保存未入选的尝试及原因。

```bash
python analyze.py --run results/transfer --episodes results/discovery/eligible.jsonl \
  --out reproduced/transfer
```

## 运行 Lean 和冻结模型

原始推理在 Linux x86_64 CPU 上完成。`setup_linux.sh` 下载锁定的 Lean 4.19.0、llama.cpp b12782 和 Kimina-Prover-Distill-1.7B Q4_K_M 并逐项核对 SHA-256。约需下载 1.65 GB，建议预留 5 GB 可用空间。原模型来自 Project Numina/Kimi，量化文件来自 mradermacher；软件、原始权重和量化文件继续按各发布方的许可使用。压缩包不含这些二进制文件。[模型卡](https://huggingface.co/project-numina/Kimina-Prover-Distill-1.7B) · [量化版本](https://huggingface.co/mradermacher/Kimina-Prover-Distill-1.7B-GGUF/tree/dc9f900692b2ab8a76914fb560d54c7d2fd9a27d)

```bash
bash setup_linux.sh
export LEAN_BIN="$PWD/.tools/lean-4.19.0-linux/bin/lean"
LLAMA="$PWD/.tools/llama/llama-server"
WEIGHTS="$PWD/.tools/kimina-1.7b-q4.gguf"
python make_cases.py --out reproduced/episodes.jsonl
python certificates.py --out reproduced/certificates
python audit.py --lean "$LEAN_BIN" --out reproduced/audit
```

复跑主实验时，建议输出到新目录。已有同一配置的运行能从完整的日志行续跑。量化算子或批次调度的差异可能影响抽样；原包中的结论可以直接从随包日志重算。

```bash
python run.py --server "$LLAMA" --model "$WEIGHTS" --lean "$LEAN_BIN" \
  --output reproduced/new_model_run --seeds 20261126 20261127 20261128 --workers 4
python supplements.py --server "$LLAMA" --model "$WEIGHTS" --lean "$LEAN_BIN" \
  --episodes data/episodes.jsonl --out reproduced/new_supplement
python discover.py --server "$LLAMA" --model "$WEIGHTS" --lean "$LEAN_BIN" \
  --out reproduced/new_discovery
# 有符合条件的自然失败时，使用相同的研究接口评估
if test -s reproduced/new_discovery/eligible.jsonl; then
  python run.py --server "$LLAMA" --model "$WEIGHTS" --lean "$LEAN_BIN" \
    --episodes reproduced/new_discovery/eligible.jsonl --output reproduced/new_transfer \
    --seeds 20261129 --workers 4
fi
```

## 结果文件

| 位置 | 内容 |
|---|---|
| `data/episodes.jsonl` | 24 道受控题的两个失败前缀、Lean 实际目标、原始报错、三个合法状态 |
| `data/Certificates.lean` | 24 个正例、24 个错误分支的反例证书、24 道公开题的参考证书 |
| `results/controlled/` | 每一次物理模型调用的原始输出、token 数、选项映射或编译结果；运行环境及哈希 |
| `results/supplement/` | 独立于历史的从零重试，以及只改标签或只改显示顺序的路由调用 |
| `results/discovery/` | 两个种子对全部教材习题的逐步记录、被选中的自然失败及抽样规则 |
| `results/transfer/` | 入选自然失败的四组干预及所有固定位置续写（有入选样本时生成） |
| `results/analysis_*/panel.csv` | 每条轨迹每个种子的四个策略结果、六个强制续写结果和实际 token 成本 |
| `results/audit/` | 每份不同成功脚本的复核索引和可阅读的 Lean 文件 |
| `third_party/` | 教材许可；具体来源见 `data/transfer/SOURCE.md` |

## 读数限制

受控样本按 8 种模板生成，每题刻意平衡正确和错误分支。它们能校验机制与统计量，无法估计真实用户遇到错误的频率。自然轨迹另用 24 道教材题收集。成功必须保留原题且通过 Lean 的公理审计；算法、研究人员和语言模型的文字评价都不能覆盖编译结果。公开题可能出现在预训练数据中。项目测量冻结模型的推理行为，没有对任何模型进行反馈蒸馏或 GRPO 训练。

## 回退动作何时值得额外采样

在同一次失败、同一个解码种子上，如果两个选择器返回同一位置，其纯选择效应精确等于零。设 `N` 为轨迹与种子的配对数，`m` 为两个选择器选出不同位置的配对数。已获得路由决定后，需要 `2N + 2m` 个固定位置续写即可重构四个绝对成功率；如果只估计 `S10−S00`，只需在发生切换的配对上保留 `2m` 个续写。全量六路续写仍可用于比较所有固定位置和事后上限。下面的命令根据真实日志删除不需要的记录，逐项核对成功计数，并计算实际输入/输出 token 数。这里衡量科研审计所需的数据，不代表线上解题加速。

```bash
python replay_budget.py --run results/controlled --out reproduced/replay_budget.json
```

## 字母偏好和续写预算的事后检查

主结果揭示了选项字母偏好和教材组的低成功率。完整研究说明见 `REPORT_ZH.md` 和 `paper/working_note.pdf`。下面的标准库命令从日志重算两项独立的事后检查。

```bash
python analyze_followup.py --results results --out reproduced/followup
```

`results/letters/calls.jsonl` 记录每种字母排列下的三个下一 token 概率；`results/budget/calls.jsonl` 记录教材组的原始 token ID、同一生成的 48-token 前缀及 192-token 上限下的完整输出。若重新运行本地模型，可使用以下命令。输入是随包已定稿的受控轨迹和教材入选名单。

```bash
python followup.py letters --server "$LLAMA" --model "$WEIGHTS" --lean "$LEAN_BIN" --out reproduced/new_letters
python followup.py budget --server "$LLAMA" --model "$WEIGHTS" --lean "$LEAN_BIN" --out reproduced/new_budget
```

收集事后检查时，在一次中断后续跑，以同一提示、概率公式及采样参数保留已完整写入的观测。续跑版按题排列概率请求以复用提示前缀，并在单次后端请求出错时继续保存其他结果。两个运行清单分别记下初始驱动的源文件哈希和保留的记录 ID。调用数按最终日志中的有效观测统计；调试和中断的请求不计入这些数。
