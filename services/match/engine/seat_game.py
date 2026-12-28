"""双人座位制引擎的公共实现：current_player / _seat_of / 弃权 / 终局。

六款原生引擎（Clobber、五子棋、点格棋、直棋、Tak、Coup）各自抄过一遍
座位映射和弃权判定。这里把多款座位制引擎的共同语义抽成一个 mixin；
Coup 的轮次由 pending 状态决定，只复用座位映射与终局字段。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, MoveResult, PlayerId, legal_result


def seat_player(state: dict[str, Any], seat: int) -> str:
    return state["seats"][seat]


def opponent_name(state: dict[str, Any], player: PlayerId) -> str:
    return next((p for p in state["players"] if p != player), player)


class SeatGameMixin:
    """双人座位制引擎的共同查询与弃权/终局实现。"""

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        return seat_player(state, state["currentSeat"])

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def _finish_winner(self, state: dict[str, Any], winner_seat: int, reason: str) -> None:
        state["finished"] = True
        state["winnerSeat"] = winner_seat
        state["winner"] = seat_player(state, winner_seat)
        state["endReason"] = reason

    def _forfeit(self, state: dict[str, Any], player: PlayerId) -> MoveResult:
        next_state = copy.deepcopy(state)
        seat = self._seat_of(state, player)
        self._finish_winner(next_state, 1 - seat, "弃权")
        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="forfeit", detail={"by": player})],
        )
