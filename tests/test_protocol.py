from __future__ import annotations

import pytest

from lora_sim.protocol import (
    AckFrame,
    DataFrame,
    FrameError,
    Reading,
    decode_frame,
    encode_ack,
    encode_data,
)


def sample_reading() -> Reading:
    return Reading(temperature_c=23.45, humidity_pct=55.2, soil_pct=41.3, battery_mv=3600)


def test_data_roundtrip() -> None:
    frame = DataFrame(node_id=3, seq=7, flags=0, reading=sample_reading())
    encoded = encode_data(frame)
    assert len(encoded) == 18
    assert decode_frame(encoded) == frame


def test_ack_roundtrip() -> None:
    frame = AckFrame(node_id=3, seq=7, status=0)
    encoded = encode_ack(frame)
    assert len(encoded) == 10
    assert decode_frame(encoded) == frame


def test_bad_crc() -> None:
    encoded = bytearray(encode_data(DataFrame(1, 1, 0, sample_reading())))
    encoded[-1] ^= 0xFF
    with pytest.raises(FrameError, match="CRC"):
        decode_frame(bytes(encoded))


def test_bad_sync() -> None:
    encoded = bytearray(encode_data(DataFrame(1, 1, 0, sample_reading())))
    encoded[0] = 0x00
    with pytest.raises(FrameError, match="sync"):
        decode_frame(bytes(encoded))


def test_bad_type() -> None:
    encoded = bytearray(encode_data(DataFrame(1, 1, 0, sample_reading())))
    encoded[3] = 0x7F
    with pytest.raises(FrameError, match="type"):
        decode_frame(bytes(encoded))
