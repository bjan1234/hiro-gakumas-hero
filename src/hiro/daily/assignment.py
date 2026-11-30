# 部分逻辑基于 KAA（kotones-auto-assistant，GPL-3.0）的 tasks/daily/assignment
"""工作（お仕事），移植 KAA tasks/daily/assignment：首页工作入口有红点就进去领奖励，再给ミニライブ、ライブ配信各派一位偶像。

- 先找好調图标的偶像，点上去看名字框变没变（没变 = 这位已经派出去了，换下一位）；看了 3 次都没有好調图标、
  或 4 次都选不上，就用默认选中的那位（同 KAA）。
- 时长按 KAA 配置的缺省 12 小时（run_daily 一直用缺省，没改过）。
- 「時短」按钮（可能花ジュエル）绝不点；含ジュエル的确认框由日常中断 Popup 只点キャンセル。
"""

from __future__ import annotations

import logging

from hiro.daily import common
from hiro.loop.skip_settings import is_ok_text
from hiro.runtime import nav
from hiro.vision.ocr import Box
from hiro.vision.textnorm import contains
from hiro.vision.ui_templates import box, tpl

import numpy as np

logger = logging.getLogger(__name__)

ENTRY = "Daily.ButtonAssignmentPartial"
HOME_BOX = "Daily.BoxHomeAssignment"
COMPLETION = "Common.ButtonCompletion"
TITLE = "Daily.IconTitleAssign"
SHORTEN = "Daily.ButtonAssignmentShortenTime"
ICONS = {"mini": "Daily.IconAssignMiniLive", "online": "Daily.IconAssignOnlineLive"}
NAMES = {"mini": "迷你演唱会", "online": "直播"}  # 给人看的（界面中文）
SELECT = "Common.ButtonSelect"
KOUCHOU = "Daily.IconAssignKouchou"
NAME_BOX = "Daily.Assignment.BoxCharName"
CONFIRM = "Common.ButtonConfirmNoIcon"
START = "Common.ButtonStart"
HOURS = {4: "Daily.Assignment.Button4Hours", 8: "Daily.Assignment.Button8Hours", 12: "Daily.Assignment.Button12Hours"}
COMPLETED, DOT = "#ff6085", "#ff134a"  # 入口上「完了」的粉色和通知红点（同 KAA）
SKIP_POINT = (12, 12)  # 空白处：点一下跳过动画（同 KAA skip()）
DURATION = 12
ATTEMPTS = 4  # 选人最多试 4 轮翻页（同 KAA max_attempts=4）
TIMEOUT = 30.0
KOUCHOU_CONFIRM_WORDS = ("他に選択可能な好調", "好調状態のアイドル", "好調状態のアイドルがいます")


def at_assignment(f) -> bool:
    """在工作页（标题出来后还有一段动画，不能只看标题，同 KAA）。"""
    return any(nav.find(f, n) is not None for n in (SHORTEN, *ICONS.values()))


def _crop(f, b) -> np.ndarray:
    return f.img[b.y1 : b.y2, b.x1 : b.x2].copy()


def _grid_box() -> Box:
    r = tpl(KOUCHOU).region
    if r is None:
        return Box(9, 692, 713, 1023)
    x, y, w, h = r
    return Box(x, y, x + w, y + h)


def _grid_crop(f) -> np.ndarray | None:
    img = getattr(f, "img", None)
    if img is None or getattr(img, "ndim", 0) < 2:
        return None
    b = _grid_box()
    h, w = img.shape[:2]
    x1, y1, x2, y2 = max(0, b.x1), max(0, b.y1), min(w, b.x2), min(h, b.y2)
    if x2 <= x1 or y2 <= y1:
        return None
    crop = img[y1:y2, x1:x2]
    if crop.size == 0 or int(crop.max()) == int(crop.min()):
        return None
    return crop.copy()


def _pick_idol(rt) -> bool:
    """选好調的偶像；返回选上没有（没选上就用默认选中的那位）。"""
    name_box = box(NAME_BOX)
    prev_grid: np.ndarray | None = None
    for attempt in range(ATTEMPTS):
        f = common.frame(rt)
        cur_grid = _grid_crop(f)
        if prev_grid is not None and cur_grid is not None and common.same(prev_grid, cur_grid):
            logger.info("好調偶像列表已滑到底（画面无变化），用默认的那位")
            return False
        icons = sorted(common.find_all(f, KOUCHOU), key=lambda m: (m.rect.x1, m.rect.y1))
        if attempt == 0 and not icons:
            rt.sleep(0.5)
            f = common.frame(rt)
            cur_grid = _grid_crop(f)
            icons = sorted(common.find_all(f, KOUCHOU), key=lambda m: (m.rect.x1, m.rect.y1))
        logger.info("选偶像第 %d 屏：找到 %d 个好調图标", attempt + 1, len(icons))
        for m in icons:
            before = _crop(common.frame(rt), name_box)
            nav.tap_match(rt, m)
            rt.sleep(1)
            if common.same(before, _crop(common.frame(rt), name_box)):
                logger.info("好調图标 (%d, %d) 点完名字未变，可能已派出，试下一个", *m.rect.center)
                continue
            logger.info("已选上好調偶像 (%d, %d)（第 %d 屏）", *m.rect.center, attempt + 1)
            return True
        if attempt < ATTEMPTS - 1:
            prev_grid = cur_grid
            logger.info("第 %d 屏未选上好調偶像，向左翻页", attempt + 1)
            rt.device.swipe(432, 896, 144, 896, duration=0.3)  # 可能在第二页（同 KAA swipe_scaled(0.6, 0.7, 0.2, 0.7)）
            rt.sleep(0.5)
    logger.info("好調的偶像都选不上或没有，用默认的那位")
    return False


def _has_jewel(texts) -> bool:
    joined = "".join(t.text.replace(" ", "").replace("　", "") for t in texts)
    return any(contains(t.text, "ジュエル") for t in texts) or contains(joined, "ジュエル")


def _is_kouchou_confirm(texts) -> bool:
    if not texts:
        return False
    joined = "".join(t.text.replace(" ", "").replace("　", "") for t in texts)
    return any(contains(joined, kw) for kw in KOUCHOU_CONFIRM_WORDS)


def _maybe_confirm_kouchou_dialog(rt, f) -> bool:
    """点「選択」后若弹出「他に選択可能な好調状態のアイドルがいます」确认框，且不含ジュエル，点「決定」放行。"""
    texts = f.texts
    if not _is_kouchou_confirm(texts):
        return False
    if _has_jewel(texts):
        logger.warning("好調提示确认框含「ジュエル」，严守红线不点击「決定」")
        return False
    if (m := nav.find(f, CONFIRM)) is not None:
        logger.warning("出现「他に選択可能な好調状態のアイドルがいます」确认框，点「決定」继续")
        nav.tap_match(rt, m)
        rt.sleep(0.5)
        return True
    ok = next((t for t in texts if is_ok_text(t.text) and t.rect.center.y > 950), None)
    if ok is not None:
        logger.warning(
            "出现「他に選択可能な好調状態のアイドルがいます」确认框，按 OCR 点「決定」%s 继续",
            tuple(ok.rect.center),
        )
        rt.device.tap(*ok.rect.center)
        rt.sleep(0.5)
        return True
    logger.warning("出现「他に選択可能な好調状態のアイドルがいます」确认框，但未找到「決定」按钮")
    return False


def _tap_when(rt, name: str, what: str, timeout: float = TIMEOUT) -> None:
    def step(f):
        if (m := nav.find(f, name)) is not None:
            nav.tap_match(rt, m)
            return True
        return None

    rt.drive(step, timeout, what, every=0.5)


def _tap_hours(rt, duration: int) -> None:
    """选时长：模板认不出时按字点「12時間」（11-27 DMM：缺省选中的 12 小时带橙色角框，模板 30 秒没认出，工作派遣整项失败）。"""
    word = f"{duration}時間"

    def step(f):
        if (m := nav.find(f, HOURS[duration])) is not None:
            nav.tap_match(rt, m)
            return True
        if _maybe_confirm_kouchou_dialog(rt, f):
            return None
        t = next((t for t in f.texts if t.text.replace(" ", "") == word and t.rect.center.y > 700), None)
        if t is not None:
            rt.device.tap(*t.rect.center)
            return True
        return None

    rt.drive(step, TIMEOUT, f"选 {duration} 小时", every=0.5)


def assign(rt, kind: str, duration: int = DURATION) -> bool:
    """在工作页给 kind（mini / online）派一位偶像；那一栏已经派出去了返回 False。"""
    f = rt.drive(lambda f: f if nav.find(f, TITLE) is not None else None, 10, "等工作页标题", every=0.5)
    icon = nav.find(f, ICONS[kind])
    if icon is None:
        logger.info("%s 已经派出去了", NAMES[kind])
        return False
    nav.tap_match(rt, icon)
    rt.drive(lambda f: True if nav.find(f, SELECT) is not None else None, 20, "等选偶像页", every=0.5)
    _pick_idol(rt)
    rt.sleep(0.5)
    _tap_when(rt, SELECT, "点「選択」")
    _tap_hours(rt, duration)
    rt.sleep(0.5)

    def finish(f):
        if at_assignment(f):
            return True
        for name in (CONFIRM, START):  # 決定する → 開始する
            if (m := nav.find(f, name)) is not None:
                nav.tap_match(rt, m)
                rt.sleep(0.5)
                return None
        return None

    rt.drive(finish, TIMEOUT, f"派出{NAMES[kind]}", every=0.5)
    return True


def run(rt, *, home: bool = True, duration: int = DURATION) -> str:
    if home:
        nav.goto_home(rt)
    f = common.frame(rt)
    area = box(HOME_BOX)
    completed = common.has_color(f.img, COMPLETED, area)
    if not completed and not common.has_color(f.img, DOT, area):
        return "工作不用处理"
    claimed = {"n": 0}

    def enter(f):
        if at_assignment(f):
            return True
        if completed and (m := nav.find(f, COMPLETION)) is not None:
            nav.tap_match(rt, m)
            claimed["n"] += 1
            rt.sleep(1)
            return None
        if (m := nav.find(f, ENTRY)) is not None:
            nav.tap_match(rt, m)
            rt.sleep(2)
        return None

    rt.drive(enter, 60, "进工作页", every=0.5)
    out = ["领了工作奖励"] if claimed["n"] else []
    for kind in ("mini", "online"):
        found = rt.wait_until(
            lambda f, k=kind: nav.find(f, ICONS[k]) is not None or nav.find(f, SHORTEN) is not None, 10
        )[1]
        if nav.find(found, ICONS[kind]) is None:
            out.append(f"{NAMES[kind]}在派")
            continue
        if assign(rt, kind, duration):
            out.append(f"派出{NAMES[kind]}")
        rt.wait_until(at_assignment, TIMEOUT)
    if home:
        nav.goto_home(rt)
    return "；".join(out)
