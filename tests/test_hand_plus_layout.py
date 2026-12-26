"""考试手牌的强化次数：卡名居中排版，末尾的「+」被下一张卡盖住时按左端位置反推（用合成的卡名栏，截图不进仓库）。"""

from hiro.vision import hif

import numpy as np
import pytest

ADV, PLUS = 19.45, 12.6  # 一个全角字 / 一个「+」的字距（720 宽）
W, H, MID = 190, 30, 95


def _bar(chars: int, plus: int, *, plus_like_last=False, cut: int | None = None):
    """卡名栏：全角字画成方块，「+」画成十字；整串居中。plus_like_last：最后一个字长得像「+」（キ / 手 / 芋）。"""
    img = np.full((H, W, 3), 240, np.uint8)
    x0 = MID - (chars * ADV + plus * PLUS) / 2

    def cross(cx, r, t):
        cy = H // 2
        img[cy - t : cy + t, int(cx - r) : int(cx + r)] = 30
        img[cy - r : cy + r, int(cx - t) : int(cx + t)] = 30

    for i in range(chars):
        x = x0 + i * ADV
        if plus_like_last and i == chars - 1:
            cross(x + ADV / 2, 8, 1)
        else:
            img[6:24, round(x + 1) : round(x + ADV - 1)] = 30
    for i in range(plus):
        cross(x0 + chars * ADV + (i + 0.5) * PLUS, 5, 1)
    return img if cut is None else img[:, :cut]


@pytest.mark.parametrize("name", ["頂点へ", "精一杯", "巻き返し", "笑顔の基本", "魅せ方の基本", "きらきら紙吹雪"])
@pytest.mark.parametrize("plus", [0, 1, 2])
def test_covered_plus_from_left_end(name, plus):
    n = len(name)
    cut = int(MID + (n * ADV - plus * PLUS) / 2) + 1  # 第一个「+」就被盖住，只露出卡名本身
    assert hif.hand_plus(_bar(n, plus, cut=cut), name, center_x=MID, covered=True) == plus


def test_second_plus_covered_is_not_read_as_one():
    n, cut = 6, int(MID + (6 * ADV + 0 * PLUS) / 2)  # 露出第一个「+」，第二个被盖住
    assert hif.hand_plus(_bar(n, 2, cut=cut), "えいえいおー", center_x=MID, covered=True) == 2


@pytest.mark.parametrize(("name", "plus"), [("キラメキ", 0), ("盛り上げ上手", 1), ("ほかほか焼き芋", 1)])
def test_last_character_shaped_like_plus_is_not_counted(name, plus):
    assert hif.hand_plus(_bar(len(name), plus, plus_like_last=True), name, center_x=MID, covered=False) == plus


def test_wrong_card_name_does_not_override_visible_plus():
    """卡面认错、字数差两个：反推会得出 3 个「+」，和露出来的 0 个差太多，不猜。"""
    bar = _bar(6, 0)
    assert hif.plus_by_layout(bar, "頂点へへ", center_x=MID) == 3
    assert hif.hand_plus(bar, "頂点へへ", center_x=MID, covered=False) is None


@pytest.mark.parametrize("name", ["トキメキ", "200%スマイル", "ブランディングの基本", None])
def test_layout_not_usable_keeps_old_reading(name):
    """首字留白大、带半角字、名字长到会缩字：左端说明不了什么，照旧（盖住的 = 未知）。"""
    n = len(name) if name else 4
    bar = _bar(min(n, 8), 1)
    assert hif.plus_by_layout(bar, name, center_x=MID) is None
    assert hif.hand_plus(bar[:, : MID + 20], name, center_x=MID, covered=True) is None
