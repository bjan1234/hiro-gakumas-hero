"""工作派遣选时长：模板认不出时按字点「12時間」（11-27 DMM 实跑：缺省选中带橙色角框，模板 30 秒没认出，整项失败）。"""

from types import SimpleNamespace as NS

from hiro.daily import assignment
from hiro.runtime.frame import Frame
from hiro.vision.ocr import Box, Text
from hiro.vision.ui_templates import Match

import numpy as np


def _frame(*texts, img=None):
    f = Frame(np.zeros((1280, 720, 3), np.uint8) if img is None else img, 0.0)
    f.__dict__["texts"] = [Text(t, Box(x - 60, y - 20, x + 60, y + 20)) for t, x, y in texts]
    return f


def test_tap_hours_falls_back_to_text(monkeypatch):
    taps = []
    monkeypatch.setattr(assignment.nav, "find", lambda f, name: None)
    f = _frame(("ミニライブ Lv12", 140, 130), ("4時間", 137, 930), ("8時間", 360, 930), ("12時間", 584, 930))
    rt = NS(device=NS(tap=lambda x, y: taps.append((x, y))), drive=lambda step, timeout, what, every=0.5: step(f))
    assignment._tap_hours(rt, 12)
    assert taps == [(584, 930)]


def test_pick_idol_swipes_when_first_screen_has_no_kouchou(monkeypatch):
    """第 1 屏没有好調图标时，等 1 拍重读后必须翻页并在第 2 屏点选好調偶像。"""
    taps, swipes = [], []
    state = {"page": 0, "selected": False}
    kouchou = Match(Box(200, 760, 234, 799), 0.9)

    def frame_fn(rt):
        img = np.zeros((1280, 720, 3), np.uint8)
        if state["selected"]:
            img[180:220, 350:550] = 200  # 名字框内有文字对比度变化
        return Frame(img, 0.0)

    def find_all(f, name):
        assert name == assignment.KOUCHOU
        return [kouchou] if state["page"] == 1 else []

    def swipe(*a, **kw):
        swipes.append((a, kw))
        state["page"] += 1

    def tap(x, y):
        taps.append((x, y))
        state["selected"] = True

    monkeypatch.setattr(assignment.common, "frame", frame_fn)
    monkeypatch.setattr(assignment.common, "find_all", find_all)
    rt = NS(device=NS(swipe=swipe, tap=tap), sleep=lambda s: None)

    assert assignment._pick_idol(rt) is True
    assert swipes == [((432, 896, 144, 896), {"duration": 0.3})]
    assert taps == [tuple(kouchou.rect.center)]


def test_pick_idol_returns_false_after_paging_when_none_found(monkeypatch):
    """所有屏都没有好調图标时，会翻页查找并在达到上限后干净返回 False。"""
    swipes = []
    monkeypatch.setattr(assignment.common, "frame", lambda rt: _frame())
    monkeypatch.setattr(assignment.common, "find_all", lambda f, name: [])
    rt = NS(
        device=NS(swipe=lambda *a, **kw: swipes.append((a, kw)), tap=lambda *a: None),
        sleep=lambda s: None,
    )

    assert assignment._pick_idol(rt) is False
    assert len(swipes) == assignment.ATTEMPTS - 1
    assert all(a == (432, 896, 144, 896) for a, _ in swipes)


def test_pick_idol_stops_early_when_avatar_grid_stops_changing(monkeypatch):
    """真实画面滑到底（头像网格区域不再变化）时提前停止翻页并返回 False。"""
    swipes = []
    img1 = np.zeros((1280, 720, 3), np.uint8)
    img1[700:800, 100:200] = 120
    img2 = np.zeros((1280, 720, 3), np.uint8)
    img2[700:800, 300:400] = 220
    pages = [img1, img2, img2]
    state = {"page": 0}

    def swipe(*a, **kw):
        swipes.append(a)
        state["page"] = min(state["page"] + 1, len(pages) - 1)

    monkeypatch.setattr(assignment.common, "frame", lambda rt: Frame(pages[state["page"]], 0.0))
    monkeypatch.setattr(assignment.common, "find_all", lambda f, name: [])
    rt = NS(device=NS(swipe=swipe, tap=lambda *a: None), sleep=lambda s: None)

    assert assignment._pick_idol(rt) is False
    assert len(swipes) == 2


def test_tap_hours_confirms_kouchou_dialog_with_template_then_picks_hours(monkeypatch):
    """点「選択」后弹出好調提示确认框（模板命中「決定」），点完后继续成功选 12 時間。"""
    taps = []
    confirm_match = Match(Box(460, 1130, 560, 1180), 0.9)
    hours_match = Match(Box(520, 890, 640, 960), 0.9)
    dialog_frame = _frame(
        ("確認", 360, 420),
        ("他に選択可能な好調状態のアイドルがいます。", 360, 600),
        ("このまま次へ進んでよろしいですか?", 360, 660),
        ("キャンセル", 210, 1155),
        ("決定", 510, 1155),
    )
    hours_frame = _frame(("4時間", 137, 930), ("8時間", 360, 930), ("12時間", 584, 930))
    frames = [dialog_frame, hours_frame]

    def find_fn(f, name):
        if f is dialog_frame and name == assignment.CONFIRM:
            return confirm_match
        if f is hours_frame and name == assignment.HOURS[12]:
            return hours_match
        return None

    def drive(step, timeout, what, every=0.5):
        for fr in frames:
            if (res := step(fr)) is not None:
                return res
        raise AssertionError("step did not finish")

    monkeypatch.setattr(assignment.nav, "find", find_fn)
    rt = NS(device=NS(tap=lambda x, y: taps.append((x, y))), drive=drive, sleep=lambda s: None)
    assignment._tap_hours(rt, 12)
    assert taps == [tuple(confirm_match.rect.center), tuple(hours_match.rect.center)]


def test_tap_hours_confirms_kouchou_dialog_with_ocr_fallback_and_ignores_unrelated(monkeypatch):
    """CONFIRM 模板未命中时兜底点 OCR「決定」(y>950)，且绝不误点普通「決定する」或无关框。"""
    taps = []
    monkeypatch.setattr(assignment.nav, "find", lambda f, name: None)

    unrelated = _frame(("お知らせ", 360, 420), ("決定する", 510, 1155), ("決定", 510, 1155))
    kouchou_dialog = _frame(
        ("確認", 360, 420),
        ("他に選択可能な好調状態の", 360, 580),
        ("アイドルがいます。", 360, 630),
        ("決定する", 510, 800),
        ("✓決定", 510, 1155),
    )
    hours_frame = _frame(("12時間", 584, 930))
    frames = [unrelated, kouchou_dialog, hours_frame]

    def drive(step, timeout, what, every=0.5):
        for fr in frames:
            if (res := step(fr)) is not None:
                return res
        raise AssertionError("step did not finish")

    rt = NS(device=NS(tap=lambda x, y: taps.append((x, y))), drive=drive, sleep=lambda s: None)
    assignment._tap_hours(rt, 12)
    assert taps == [(510, 1155), (584, 930)]


def test_tap_hours_never_confirms_kouchou_dialog_when_jewel_present(monkeypatch):
    """安全边界：确认框含「ジュエル」时绝不点「決定」（即使文本同时含好調提示）。"""
    taps = []
    confirm_match = Match(Box(460, 1130, 560, 1180), 0.9)
    monkeypatch.setattr(assignment.nav, "find", lambda f, name: confirm_match if name == assignment.CONFIRM else None)

    jewel_dialog = _frame(
        ("確認", 360, 420),
        ("他に選択可能な好調状態のアイドルがいます。", 360, 580),
        ("ジュエルを50個消費しますか？", 360, 640),
        ("キャンセル", 210, 1155),
        ("決定", 510, 1155),
    )
    rt = NS(device=NS(tap=lambda x, y: taps.append((x, y))), sleep=lambda s: None)

    assert assignment._maybe_confirm_kouchou_dialog(rt, jewel_dialog) is False
    assert taps == []


def test_pass_stops_after_first_empty_screen_once_claimed(monkeypatch):
    """通行证：领到过以后碰到一整屏没有可领的就停，不再拖到底（11-27 用户）。"""
    from hiro.daily import mission_reward as mr

    screens = [[], [1, 1], [], [1], []]  # 第 2 屏能领 2 个，第 3 屏没有：停在这里，第 4 屏那个不该碰（实际不会出现）
    state = {"i": 0, "left": list(screens[0]), "scrolls": 0}

    def claim(rt):
        if state["left"]:
            state["left"].pop()
            return True
        return False

    def scroll(rt, rect, bar, step):
        state["i"] += 1
        state["scrolls"] += 1
        state["left"] = list(screens[state["i"]])

    monkeypatch.setattr(mr, "_enter", lambda *a: None)
    monkeypatch.setattr(mr, "_claim_one_pass", claim)
    monkeypatch.setattr(mr.common, "frame", lambda rt: NS(img=None))
    monkeypatch.setattr(mr.common, "scrollbar", lambda img, rect: NS(position=state["i"] / 10))
    monkeypatch.setattr(mr.common, "scroll_by", scroll)
    rt = NS(sleep=lambda s: None)
    assert mr.claim_pass(rt) == 2 and state["scrolls"] == 2
