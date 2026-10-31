"""Gateway-side frame validation, deduplication and ACK."""

from __future__ import annotations

from dataclasses import dataclass

from lora_sim.protocol import AckFrame, DataFrame, FrameError, decode_frame, encode_ack


@dataclass(frozen=True, slots=True)
class ReceivedReading:
    time_s: float
    frame: DataFrame


class Gateway:
    def __init__(self) -> None:
        self.seen: set[tuple[int, int]] = set()
        self.readings: list[ReceivedReading] = []

    def process(self, frame_bytes: bytes, now: float) -> tuple[bytes, bool]:
        frame = decode_frame(frame_bytes)
        if not isinstance(frame, DataFrame):
            raise FrameError("expected data frame")
        key = (frame.node_id, frame.seq)
        is_new = key not in self.seen
        if is_new:
            self.seen.add(key)
            self.readings.append(ReceivedReading(now, frame))
        ack = AckFrame(node_id=frame.node_id, seq=frame.seq, status=0)
        return encode_ack(ack), is_new

    @property
    def unique_count(self) -> int:
        return len(self.readings)
