# 进度

> 最后更新：2026-12-29

## 现在

- [x] 二进制帧协议（18B DATA / 10B ACK，CRC-16，16 位序号）
- [x] Python 网络仿真：路径损耗、阴影、碰撞、捕获效应、重传、去重、能量
- [x] 链路预算 + SF 扫描（另一轮补充）
- [x] 信道模型按 SX1276 手册灵敏度表建模（125/250/500 kHz，Band 1 值）；捕获门限 6 dB 可配置
- [x] 默认频率改为 433 MHz，与 E32-433T20D 一致；路径损耗按频率计算
- [x] 串口链路测试工具 `lora-linktest`（send / recv / both / report，阶段 1 透传 PDR 测试）
- [x] 31 个测试；ruff 通过
- [x] 四组场景评估 + SF/距离参数扫描
- [x] 硬件 bring-up 清单
- [x] ESP32 节点/网关固件骨架（CI 通过）
- [x] 硬件/PCB/电源/前端设计文档
- [ ] 实物节点/网关
- [ ] 距离/功耗实测
- [ ] PCB 打样
- [ ] 论文

## 参考结果（433 MHz，10 节点，24h，60s，2 retries）

| 场景 | PDR | 时延 | 电池寿命 |
| --- | --- | --- | --- |
| SF7 / 1km | 1.000 | 0.00s | 636d |
| SF12 / 1km | 1.000 | 0.00s | 78d |
| SF7 / 10km | 0.982 | 0.61s | 502d |
| SF12 / 10km | 1.000 | 0.01s | 78d |

## 下一步

1. 阶段 1 购物：E32-433T20D ×2（带天线）+ USB-TTL ×2，约 60–70 元。
2. 到货后按 [bringup.md](docs/bringup.md) 第 2 步：先接天线再上电，用 `lora-linktest both` 测 10 m / 100 m 的 PDR，记录坏帧。
3. 读 E32 手册：M0/M1 四种模式、配置模式读 RSSI；再开 issue 把 RSSI 读数加进工具。
4. 2027 找导师；画原理图/PCB；阶段 2 买经典 ESP32 ×2 跑节点/网关固件。
5. 实物距离/功耗测试，与仿真对比，用实测校准灵敏度和捕获门限。
6. 2029 论文/答辩。

## 命令

```bash
.venv\Scripts\python -m lora_sim simulate --nodes 10 --hours 24 --interval 60 --out output/sim.csv --summary output/sim.json
.venv\Scripts\python -m pytest -q
.venv\Scripts\lora-linktest both --send-port COM3 --recv-port COM4 --count 100 --interval 1.0
pio run -d firmware/node
pio run -d firmware/gateway
```
