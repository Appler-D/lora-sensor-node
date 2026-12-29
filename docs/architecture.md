# 架构

## 目标

一个电池供电的 LoRa 传感器节点，周期采集环境数据，可靠送到网关；网关校验、ACK、去重并输出 JSON。

## 系统框图

```mermaid
flowchart LR
    S[Sensor + analog front-end] --> ADC[ADC]
    ADC --> MCU[ESP32 node]
    MCU --> E32N[E32 LoRa UART]
    E32N -. LoRa .-> E32G[E32 LoRa UART]
    E32G --> GW[ESP32 gateway]
    GW --> USB[USB serial JSON]
    USB --> PC[PC / plots]
```

## 角色

| 角色 | 职责 |
| --- | --- |
| Node | 采样、打包、CRC、发送、等 ACK、重传、深睡 |
| Gateway | 收帧、CRC 校验、去重、回 ACK、USB JSON |
| PC | 记录、分析、画图；后期可加数据库/网页 |

## 通信

- 物理层：LoRa（E32-433T20D 或 E22-868 模块，UART 透传）。
- 帧：18 字节数据 / 10 字节 ACK；CRC-16/CCITT-FALSE。
- 重传：节点最多重试 2 次；网关按 `(node_id, seq)` 去重。
- 16 位序号避免 8 位回绕导致的误去重（仿真里真实踩过）。

## 能量

- 节点大部分时间深睡；E32 用 MOSFET 断电。
- 一次上报能量 ≈ 唤醒 + 采样 + TX + ACK 接收 + 睡眠。
- 占空比与电池寿命是核心取舍；SF12 更远但更费电。

## 仿真 vs 实物

- 仿真：路径损耗、阴影、手册灵敏度、碰撞与捕获效应、重传、去重、能量模型；可复现。
- 实物：E32 模块、天线、电源、传感器前端、PCB；需要实测 RSSI/SNR/功耗。
- 两者共用同一帧协议，仿真结果用于选 SF/距离/重传，不替代实测。

## 模块

| 模块 | 职责 |
| --- | --- |
| `protocol.py` | 帧编码/解码、CRC |
| `channel.py` | LoRa 空口/路径损耗/PDR |
| `node.py` | 传感器模型、节点状态 |
| `gateway.py` | 去重、ACK |
| `simulation.py` | 离散时间网络仿真、能量/指标 |
| `cli.py` | `simulate` / `decode` |
| `firmware/node` | ESP32 + E32 节点固件 |
| `firmware/gateway` | ESP32 + E32 网关固件 |

## 边界

- 微电子部分聚焦传感器前端、电源、PCB/射频布局，不是 IC 设计。
- 仿真不是实物；论文必须分开写“仿真结果”和“实测结果”。
- 不碰市电；电池/充电安全见 `safety.md`。
