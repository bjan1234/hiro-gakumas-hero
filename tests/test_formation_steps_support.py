"""开局第 2 步支援卡核对（hiro.produce.formation_steps.check_support）：等翻页动画停、全认不出不算通过（账号 2 11-16）。"""

from hiro.produce import formation_steps
from hiro.produce.formation_check import FormationMismatch

import pytest

PLAN = {"support": {"set": 20, "own": [{"support_card_id": f"s{i}"} for i in range(5)]}}


def _reads(seq, monkeypatch):
    it = iter(seq)
    monkeypatch.setattr("hiro.vision.support_screens.read_support_formation", lambda img: next(it))


def _page(ids):
    return {"view": "step2", "number": 20, "slots": [{"support_card_id": i} for i in ids]}


def test_waits_for_settled_then_passes(monkeypatch, caplog):
    _reads([_page([None] * 5), _page([None, "s1", "s2", "s3", "s4"]), _page([f"s{i}" for i in range(5)])], monkeypatch)
    caplog.set_level("INFO")
    formation_steps.check_support("img", PLAN, 20, shoot=lambda: "img", sleep=lambda s: None)
    assert "核对通过" in caplog.text


def test_all_unknown_after_waiting_is_not_a_pass(monkeypatch):
    _reads([_page([None] * 5)] * 20, monkeypatch)
    with pytest.raises(FormationMismatch, match="都认不出"):
        formation_steps.check_support("img", PLAN, 20, shoot=lambda: "img", sleep=lambda s: None)


def test_partial_unknown_logs_incomplete(monkeypatch, caplog):
    _reads([_page([None, "s1", "s2", "s3", "s4"])] * 20, monkeypatch)
    caplog.set_level("INFO")
    formation_steps.check_support("img", PLAN, 20, shoot=lambda: "img", sleep=lambda s: None)
    assert "核对不完整" in caplog.text and "核对通过" not in caplog.text


def test_two_blank_reads_do_not_count_as_settled(monkeypatch, caplog):
    """11-21 DMM：翻号后动画慢，连续几帧 5 格全空。两次全空不算「稳了」，接着等到认出来。"""
    _reads([_page([None] * 5)] * 4 + [_page([f"s{i}" for i in range(5)])], monkeypatch)
    caplog.set_level("INFO")
    formation_steps.check_support("img", PLAN, 20, shoot=lambda: "img", sleep=lambda s: None)
    assert "核对通过" in caplog.text


def test_step3_blank_reads_keep_waiting(monkeypatch):
    """第 3 步回忆图标：两次一格认不出不算停稳，等到认出来的那一帧。"""
    frames = iter(["blank", "blank", "blank", "full"])
    reads = {"blank": [{"known": False}] * 4, "full": [{"known": True, "card": c} for c in ("a", "b", "c", "d")]}
    monkeypatch.setattr("hiro.vision.memory_icons.read_step3_icons", lambda img: reads[img])
    monkeypatch.setattr("hiro.vision.memory_icons.card_key", lambda c: c)
    img = formation_steps.settled_step3(
        lambda: next(frames), {"memory": {"cards": ["a", "b", "c", "d"]}}, sleep=lambda s: None
    )
    assert img == "full"


def test_unrecognized_page_is_not_a_pass(monkeypatch, caplog):
    """11-29 审查：等完还没认出第 2 步页面（标题 OCR 读歪），原来只记警告、照样打「核对通过」。现在停下，不开局。"""
    _reads([None] * 20, monkeypatch)
    caplog.set_level("INFO")
    with pytest.raises(FormationMismatch, match="没认出第 2 步"):
        formation_steps.check_support("img", PLAN, 20, shoot=lambda: "img", sleep=lambda s: None)
    assert "核对通过" not in caplog.text


def test_mismatch_is_clean_stop_and_forgets_written(monkeypatch, tmp_path):
    """对不上：FormationMismatch 是 ResumeBlocked（主循环干净地停，退出码 3）；方案文件里支援卡的「已写入」去掉，下次开局会重写。"""
    import json

    from hiro.brain import formation_plan as fp
    from hiro.loop.errors import ResumeBlocked

    plan = dict(PLAN, version=fp.PLAN_VERSION, family="hif", idol={"idol_card_id": "i_card-amao-3-018"},
                written={"hif": {"what": ["memory", "support"]}})  # fmt: skip
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    monkeypatch.setenv("HIRO_FORMATION_PLAN", str(path))
    _reads([_page(["s0", "s1", "s2", "s3", "x9"])] * 20, monkeypatch)
    with pytest.raises(ResumeBlocked, match="方案外的卡"):
        formation_steps.check_support("img", plan, 20, shoot=lambda: "img", sleep=lambda s: None)
    assert fp.unwritten(json.loads(path.read_text(encoding="utf-8")), "hif") == ["support"]
    assert issubclass(FormationMismatch, ResumeBlocked)
    from hiro.produce.memory_select import MemoryMismatch

    assert issubclass(MemoryMismatch, ResumeBlocked)


def test_forget_written_leaves_other_idol_alone(tmp_path):
    import json

    from hiro.brain import formation_plan as fp

    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"idol": {"idol_card_id": "i_card-kcna-3-019"}, "written": {"hif": {"what": ["support"]}}}),
                    encoding="utf-8")  # fmt: skip
    assert fp.forget_written(path, "hif", ("support",), idol="i_card-skin-amao-3-018") is False
    assert fp.forget_written(path, "hif", ("support",), idol="i_card-skin-kcna-3-019") is True
    assert "hif" not in json.loads(path.read_text(encoding="utf-8"))["written"]
