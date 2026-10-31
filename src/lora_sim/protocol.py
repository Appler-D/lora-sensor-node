"""Binary frame protocol for the LoRa sensor node."""

from __future__ import annotations

import struct
from dataclasses import dataclass

SYNC = b"\xaa\x55"
VERSION = 1
TYPE_DATA = 1
TYPE_ACK = 2
DATA_LEN = 18
ACK_LEN = 10

_DATA_STRUCT = struct.Struct("<BBBHBhHHH")
_ACK_STRUCT = struct.Struct("<BBBHB")


class FrameError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Reading:
    temperature_c: float
    humidity_pct: float
    soil_pct: float
    battery_mv: int


@dataclass(frozen=True, slots=True)
class DataFrame:
    node_id: int
    seq: int
    flags: int
    reading: Reading


@dataclass(frozen=True, slots=True)
class AckFrame:
    node_id: int
    seq: int
    status: int = 0


def crc16_ccitt(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def _u8(value: int) -> int:
    return max(0, min(255, int(value)))


def _u16(value: int) -> int:
    return max(0, min(0xFFFF, int(value)))


def _i16(value: int) -> int:
    return max(-0x8000, min(0x7FFF, int(value)))


def encode_data(frame: DataFrame) -> bytes:
    reading = frame.reading
    payload = _DATA_STRUCT.pack(
        VERSION,
        TYPE_DATA,
        _u8(frame.node_id),
        _u16(frame.seq),
        _u8(frame.flags),
        _i16(round(reading.temperature_c * 100)),
        _u16(round(reading.humidity_pct * 100)),
        _u16(round(reading.soil_pct * 100)),
        _u16(reading.battery_mv),
    )
    return SYNC + payload + struct.pack("<H", crc16_ccitt(payload))


def encode_ack(frame: AckFrame) -> bytes:
    payload = _ACK_STRUCT.pack(
        VERSION,
        TYPE_ACK,
        _u8(frame.node_id),
        _u16(frame.seq),
        _u8(frame.status),
    )
    return SYNC + payload + struct.pack("<H", crc16_ccitt(payload))


def decode_frame(data: bytes) -> DataFrame | AckFrame:
    if len(data) < 7:
        raise FrameError("frame too short")
    if data[:2] != SYNC:
        raise FrameError("bad sync")
    version = data[2]
    frame_type = data[3]
    if version != VERSION:
        raise FrameError(f"unsupported version: {version}")

    if frame_type == TYPE_DATA:
        if len(data) != DATA_LEN:
            raise FrameError(f"bad data length: {len(data)}")
        payload = data[2:-2]
        expected = int.from_bytes(data[-2:], "little")
        if crc16_ccitt(payload) != expected:
            raise FrameError("bad CRC")
        _, _, node_id, seq, flags, temp, humidity, soil, battery = _DATA_STRUCT.unpack(payload)
        return DataFrame(
            node_id=node_id,
            seq=seq,
            flags=flags,
            reading=Reading(
                temperature_c=temp / 100.0,
                humidity_pct=humidity / 100.0,
                soil_pct=soil / 100.0,
                battery_mv=battery,
            ),
        )

    if frame_type == TYPE_ACK:
        if len(data) != ACK_LEN:
            raise FrameError(f"bad ack length: {len(data)}")
        payload = data[2:-2]
        expected = int.from_bytes(data[-2:], "little")
        if crc16_ccitt(payload) != expected:
            raise FrameError("bad CRC")
        _, _, node_id, seq, status = _ACK_STRUCT.unpack(payload)
        return AckFrame(node_id=node_id, seq=seq, status=status)

    raise FrameError(f"unknown frame type: {frame_type}")
