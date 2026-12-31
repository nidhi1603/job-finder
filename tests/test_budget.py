import asyncio
from datetime import timedelta

from jobfinder import sources
from jobfinder.models import Board
from jobfinder.run import board_key, reading_order, window_for
from jobfinder.state import State
from jobfinder.text import now_utc

NOW = now_utc()


def test_priority_boards_first_then_longest_unread():
    s = State()
    s.mark_board("lever:b", NOW, True)
    s.mark_board("lever:c", NOW - timedelta(days=3), True)
    boards = [Board("lever", "b", "", "broad"), Board("lever", "c", "", "broad"), Board("lever", "a", "", "broad"),
              Board("lever", "f", "", "funded")]
    assert [b.token for b in reading_order(boards, s)] == ["f", "a", "c", "b"]


def test_window_covers_the_gap_since_this_board_was_read():
    s = State(meta={"last_run": NOW.strftime("%Y-%m-%dT%H:%MZ")})
    b = Board("lever", "b", "", "broad")
    s.mark_board(board_key("lever", "b"), NOW - timedelta(days=5), True)
    s.mark_board(board_key("lever", "b"), NOW, False)          # a later incomplete read must not shrink it
    assert window_for(b, s, NOW, False) >= 7
    assert window_for(b, s, NOW, True) == 15


def test_boards_after_the_deadline_are_left_for_next_run(monkeypatch):
    async def slow(client, board):
        await asyncio.sleep(0.05)
        return []
    monkeypatch.setitem(sources.LISTERS, "lever", slow)

    async def go():
        deadline = asyncio.get_running_loop().time() + 0.12
        limits = sources.make_limits(1)
        return await asyncio.gather(*(sources.list_board(None, Board("lever", str(i), "", "broad"), limits, deadline=deadline)
                                      for i in range(20)))
    out = asyncio.run(go())
    assert out[0] == [] and out[-1] is None
