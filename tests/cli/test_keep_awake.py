"""任务运行时防休眠（11-27 用户）：有任务在跑时持有；最后一个结束后再撑 grace 秒（跑完关游戏要几秒）才放开。"""

from hiro.cli import keep_awake


class _B:
    def __init__(self):
        self.calls = []

    def hold(self):
        self.calls.append("hold")
        return True

    def release(self):
        self.calls.append("release")


def test_hold_while_running_and_grace_after():
    now = [0.0]
    b = _B()
    k = keep_awake.KeepAwake(b, grace=120, clock=lambda: now[0])
    k._ensure_thread = lambda: None  # 测试里手动 step
    k.acquire()
    k.acquire()  # 两个任务
    k.step()
    assert b.calls == ["hold"]
    k.release()
    k.step()
    assert b.calls == ["hold"]  # 还有一个在跑
    k.release()
    now[0] = 60
    k.step()
    assert b.calls == ["hold"]  # 结束不到 2 分钟：照样撑着（关游戏、下一项）
    now[0] = 121
    k.step()
    assert b.calls == ["hold", "release"]
    k.acquire()
    k.step()
    assert b.calls == ["hold", "release", "hold"]


def test_disabled_by_env(monkeypatch):
    monkeypatch.setenv("HIRO_KEEP_AWAKE", "0")
    assert keep_awake.shared() is None


def test_backend_failure_does_not_break(monkeypatch):
    class Bad:
        def hold(self):
            raise OSError("不支持")

    k = keep_awake.KeepAwake(Bad(), clock=lambda: 0.0)
    k._ensure_thread = lambda: None
    k.acquire()
    k.step()  # 不抛
    assert not k._held


def test_thread_holds_and_releases_for_real():
    """常驻线程真的会持有、到时放开（grace 设 0）。"""
    import time

    b = _B()
    k = keep_awake.KeepAwake(b, grace=0, poll=0.05)
    k.acquire()
    for _ in range(100):
        if b.calls == ["hold"]:
            break
        time.sleep(0.02)
    assert b.calls == ["hold"]
    k.release()
    for _ in range(100):
        if b.calls == ["hold", "release"]:
            break
        time.sleep(0.02)
    assert b.calls == ["hold", "release"]
