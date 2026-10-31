from __future__ import annotations

import pytest

from lora_sim.gateway import Gateway
from lora_sim.protocol import AckFrame, DataFrame, FrameError, Reading, decode_frame, encode_data


def test_gateway_deduplicates() -> None:
    gateway = Gateway()
    data = encode_data(DataFrame(1, 5, 0, Reading(23.0, 55.0, 40.0, 3600)))
    ack, is_new = gateway.process(data, 0.0)
    assert is_new is True
    assert isinstance(decode_frame(ack), AckFrame)
    _, is_new_again = gateway.process(data, 1.0)
    assert is_new_again is False
    assert gateway.unique_count == 1


def test_gateway_rejects_ack_as_data() -> None:
    gateway = Gateway()
    ack = encode_frame_ack()
    with pytest.raises(FrameError, match="data"):
        gateway.process(ack, 0.0)


def encode_frame_ack() -> bytes:
    from lora_sim.protocol import encode_ack

    return encode_ack(AckFrame(1, 1, 0))
