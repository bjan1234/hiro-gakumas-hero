"""本战搜索预算：旧 Rust 包退回老参数、理由里写清搜了几种牌序。用桩，不要模拟器主数据（CI 上也跑）。"""

from hiro.search import advisor as sa

import pytest


class _Rs:
    def __init__(self, error=None):
        self.calls, self.error = [], error

    def search(self, rx, prefix, free, **kw):
        self.calls.append(kw)
        if self.error and "playouts" in kw:
            raise TypeError(self.error)
        return {"best": ("end",)}


@pytest.fixture()
def adv(monkeypatch):
    from hiro.brain.state import CAMPUS_HIRO

    monkeypatch.setattr(sa, "_rs", lambda: None)
    return sa.SearchAdvisor(CAMPUS_HIRO, None)


def test_old_rust_package_falls_back_to_old_budget(adv):
    """旧包不认 playouts：退回 8 种牌序、15 秒照常搜，之后的步直接用老参数，不每步先报一次错。"""
    rs = _Rs("search() got an unexpected keyword argument 'playouts'")
    for _ in range(2):
        assert adv._search(rs, None, [], 1)["best"] == ("end",)
    assert ["playouts" in c for c in rs.calls] == [True, False, False]
    assert all((c["worlds"], c["seconds"]) == (8, 15.0) for c in rs.calls[1:])


def test_other_type_errors_are_not_swallowed(adv):
    rs = _Rs("argument 'free_turns': 'str' object cannot be converted")
    with pytest.raises(TypeError, match="free_turns"):
        adv._search(rs, None, [], 1)
    assert len(rs.calls) == 1 and not adv.old_rs


@pytest.mark.parametrize(
    "voted, completed, stop, has, no",
    [
        (32, 32, "done", ["32/32"], ["提前", "时间不够"]),
        (20, 20, "decided", ["20/32", "提前"], ["时间不够"]),
        (22, 0, "decided", ["22/32", "提前", "时间不够", "只有 0 个"], []),  # 慢电脑：每种都没搜够，票数先定了
        (32, 5, "time", ["32/32", "时间不够", "只有 5 个"], ["提前"]),
    ],
)
def test_note_says_how_many_worlds_were_really_searched(voted, completed, stop, has, no):
    note = sa.worlds_note({"worlds": [()] * voted, "planned": 32, "completed": completed, "stop": stop})
    assert all(x in note for x in has) and not any(x in note for x in no)


def test_note_when_nothing_to_search():
    assert "没搜" in sa.worlds_note({"worlds": [], "planned": 0, "completed": 0, "stop": "done"})


def test_note_for_old_package():
    assert sa.worlds_note({"worlds": [()] * 8}) == "8 个世界"
