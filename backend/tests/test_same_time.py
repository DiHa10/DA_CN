"""Hai yêu cầu chạy cùng lúc không được phá kết quả của nhau."""

import sys
import threading

from fastapi import HTTPException

from app.ratelimit import SlidingWindow


def _run(targets) -> None:
    threads = [threading.Thread(target=t) for t in targets]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def test_limit_holds_when_many_threads_hit_together():
    worst = 0
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)  # đổi luồng liên tục để lộ khoảng hở giữa kiểm tra và ghi
    try:
        for _ in range(200):
            window, passed, gate = SlidingWindow(5, 60, "x"), [], threading.Barrier(12)

            def hit():
                gate.wait()
                try:
                    window.hit("k")
                    passed.append(1)
                except HTTPException:
                    pass

            _run([hit] * 12)
            worst = max(worst, len(passed))
    finally:
        sys.setswitchinterval(interval)
    assert worst == 5
