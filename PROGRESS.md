# 进度

> 最后更新：2026-12-29

## 现在

- [x] 二进制帧协议（18B DATA / 10B ACK，CRC-16，16 位序号）
- [x] Python 网络仿真：路径损耗、阴影、碰撞、捕获效应、重传、去重、能量
- [x] 链路预算 + SF 扫描（另一轮补充）
- [x] 信道模型按 SX1276 手册灵敏度表建模（125/250/500 kHz）；捕获门限 6 dB 可配置
- [x] 23 个测试；ruff 通过
- [x] 四组场景评估 + SF/距离参数扫描
- [x] 硬件 bring-up 清单
- [x] ESP32 节点/网关固件骨架（CI 通过）
- [x] 硬件/PCB/电源/前端设计文档
- [ ] 实物节点/网关
- [ ] 距离/功耗实测
- [ ] PCB 打样
- [ ] 论文

## 参考结果（10 节点，24h，60s，2 retries）

| 场景 | PDR | 时延 | 电池寿命 |
| --- | --- | --- | --- |
| SF7 / 1km | 1.000 | 0.00s | 636d |
| SF12 / 1km | 1.000 | 0.00s | 78d |
| SF7 / 10km | 0.676 | 1.53s | 334d |
| SF12 / 10km | 1.000 | 0.06s | 76d |

## 下一步

1. 推送公开仓库；等 CI 编译固件。
2. 2027 找导师；画原理图/PCB；买模块。
3. 实物距离/功耗测试；与仿真对比。
4. 2029 论文/答辩。

## 命令

```bash
.venv\Scripts\python -m lora_sim simulate --nodes 10 --hours 24 --interval 60 --out output/sim.csv --summary output/sim.json
.venv\Scripts\python -m pytest -q
pio run -d firmware/node
pio run -d firmware/gateway
```
