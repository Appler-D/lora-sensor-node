# AGENTS.md

## 先读

- `README.md`
- `docs/architecture.md`
- `docs/protocol.md`
- `docs/hardware.md`

## 规则

- 这是公开的毕业设计项目；不写个人隐私/GPA/学校面试信息。
- 不编造实测数据；仿真与实测分开标注。
- 改协议同步 `src/lora_sim/protocol.py`、`firmware/node`、`firmware/gateway`、`docs/protocol.md`。
- 仿真结果必须可用 `python -m lora_sim simulate ...` 复现；固定 seed。
- 硬件安全见 `docs/safety.md`。

## 命令

```bash
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m lora_sim simulate --nodes 10 --hours 24 --interval 60 --out output/sim.csv --summary output/sim.json
.venv\Scripts\python -m lora_sim sweep --nodes 5 --hours 6 --sf 7 9 12 --distances 1000 5000 10000 --out output/sweep.csv --summary output/sweep.json
pio run -d firmware/node
pio run -d firmware/gateway
```

## 提交

- `feat:` / `fix:` / `docs:` / `test:` 前缀，中文描述。
- 硬件未验证的功能在 README/PROGRESS 标注。
