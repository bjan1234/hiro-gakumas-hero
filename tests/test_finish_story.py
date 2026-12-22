"""结算收尾路上插的剧情（12-21 实机：选拔打完、选完照片，去本战开始页前播「親愛度 第33話」）：原来当认不出的画面一直点左上角空白，
台词一句句被点过去。现在和主循环一样点 SKIP，未读的停下等人。"""

import os
from pathlib import Path

from hiro.runtime import finish, scenes, unread_story
from hiro.runtime.frame import Frame
from hiro.vision import quick
from hiro.vision.ocr import Box, Text

import pytest
from test_opening import frame, rig  # 同目录（pytest 把测试目录放进 sys.path）


def T(text, x, y):
    return Text(text, Box(x - 20, y - 10, x + 20, y + 10))


BAR = [T("SKIP", 235, 1201), T("ログ", 371, 1200), T("DD AUTO", 487, 1200), T("DD早送り", 625, 1199)]
STORY = [T("親愛度", 49, 50), T("第33話", 62, 80), T("佑芽", 84, 927), T("欢迎回来", 133, 994), *BAR]
CONFIRM = [T("スキップ確認", 152, 938), T("未読のコミュです", 152, 1020), T("スキップしますか?", 160, 1056),
           T("キャンセル", 212, 1162), T("決定", 523, 1161)]  # fmt: skip
START = [T("開始確認", 360, 60)]


@pytest.fixture
def game(monkeypatch):
    def make(frames, on_tap):
        rt, t = rig(monkeypatch, frames, on_tap)
        monkeypatch.setattr(scenes, "screen_texts", lambda img: rt.screen.frame.texts)
        return rt, t

    return make


def test_unread_story_on_the_way_waits_for_the_player(monkeypatch, game):
    monkeypatch.setenv("HIRO_UNREAD_STORY", "stop")
    waited = []

    def handle(*, cancel, **kw):
        cancel()
        waited.append(1)
        return "left"

    monkeypatch.setattr(unread_story, "handle", handle)

    def on_tap(taps):
        return {(235, 1201): [frame({}, CONFIRM)], (212, 1162): [frame({}, START)]}.get(taps[-1])

    rt, _ = game([frame({}, STORY)], on_tap)
    assert finish.finish_produce_end(rt) is True
    assert rt.raw_device.taps == [(235, 1201), (212, 1162)] and waited == [1]  # 没点过台词，也没点「決定」


def test_read_story_is_skipped_once(monkeypatch, game):
    """读过的剧情点 SKIP 直接跳；还在淡出时不连点（第二下会落到下一页上）。"""
    monkeypatch.setenv("HIRO_UNREAD_STORY", "stop")
    rt, _ = game([frame({}, STORY)], lambda taps: [frame({}, STORY)] * 3 + [frame({}, START)])
    assert finish.finish_produce_end(rt) is True
    assert rt.raw_device.taps == [(235, 1201)]


def test_line_with_a_start_page_word_is_still_story(monkeypatch, game):
    """台词里说到「本戦へ」不当成本战开始页。"""
    monkeypatch.setenv("HIRO_UNREAD_STORY", "stop")
    line = [T("さあ、本戦へ", 200, 994), *BAR]
    rt, _ = game([frame({}, line)], lambda taps: [frame({}, START)])
    assert finish.finish_produce_end(rt) is True and rt.raw_device.taps == [(235, 1201)]


def test_unreadable_skip_uses_the_bar_template(monkeypatch, game):
    """底栏认得出、SKIP 三个字没读到：按底栏模板的位置点，不点台词。"""
    monkeypatch.setenv("HIRO_UNREAD_STORY", "stop")
    monkeypatch.setattr(quick, "commu_bar", lambda img: True)
    rt, _ = game([frame({}, [t for t in STORY if t.text != "SKIP"])], lambda taps: [frame({}, START)])
    monkeypatch.setattr(quick, "commu_bar", lambda img: rt.screen.frame.texts != START)
    assert finish.finish_produce_end(rt) is True and rt.raw_device.taps == [finish.COMMU_SKIP_TAP]


def test_real_story_frame():
    """实机帧：12-21 20:43 选拔收尾路上的剧情。"""
    import cv2

    root = Path(os.environ.get("HIRO_FIXTURES", Path(__file__).parent / "fixtures"))
    path = root / "pages" / "finish-story-dmm-20261221.jpg"
    if not path.exists():
        pytest.skip("需要实机截图 pages/finish-story-dmm-20261221.jpg")
    f = Frame(cv2.imread(str(path)), 0.0)
    assert unread_story.is_commu([t.text for t in f.texts]) and quick.commu_bar(f.img)


def _stop_mode(monkeypatch, handle):
    monkeypatch.setenv("HIRO_UNREAD_STORY", "stop")
    monkeypatch.setattr(unread_story, "handle", handle)


def test_dialog_without_its_title_still_waits(monkeypatch, game):
    """确认框的标题没读到、正文读到了：照样停下等人，不点「決定」。"""

    def handle(*, cancel, **kw):
        cancel()
        return "left"

    _stop_mode(monkeypatch, handle)
    rt, _ = game([frame({}, CONFIRM[1:])], lambda taps: [frame({}, START)])
    assert finish.finish_produce_end(rt) is True and rt.raw_device.taps == [(212, 1162)]


def test_unreadable_cancel_is_retried(monkeypatch, game):
    """「キャンセル」一时没读到：不直接停掉这一局，下一拍再试，期间一下都不点。"""
    calls = []

    def flaky(**kw):
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("未读剧情确认框上没找到「キャンセル」")
        rt.screen.shot = lambda: frame({}, START)
        return "left"

    _stop_mode(monkeypatch, flaky)
    rt, _ = game([frame({}, CONFIRM)], None)
    assert finish.finish_produce_end(rt) is True and len(calls) == 3 and rt.raw_device.taps == []
