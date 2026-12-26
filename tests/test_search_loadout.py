"""任务 ②：这一局的编成 → 合成开局的 P 道具 / 支援卡 / 回忆附魔。"""

from hiro.search import loadout as lo

import pytest

pytestmark = pytest.mark.sim_master


def test_memory_ability_text_maps_to_hif_skill():
    sid = next(s for s, d in lo.hif_memory_skills().items() if "デイドリーミング使用後" in d)
    ocr = "試験ごとに、以降1回まで、デイドリーミング 使用後、ランダムな山札か捨札の眠気を除外に移動 H.I.F専用 重複発動不可"
    assert lo.skills_from_abilities([ocr, "初期ダンス上昇+20", ocr]) == [sid]


def test_run_loadout_from_plan_and_ledger():
    plan = {
        "support": {
            "own": [{"support_card_id": "s_card-3-0029", "level": 60}],
            "rental": {"support_card_id": "s_card-3-0010", "level": 60},
        },
        "memory": {"chosen": [{"card_id": "x", "abilities": ["以降1回まで、デイドリーミング使用後、眠気を除外"]}]},
    }
    got, notes = lo.run_loadout({"items": ["pitem_02-3-062-0"]}, plan)
    assert got["items"] == ("pitem_02-3-062-0",)
    assert [s["_supportCardId"] for s in got["supports"]] == ["s_card-3-0029", "s_card-3-0010"]
    assert len(got["skills"]) == 1 and not notes


def test_missing_sources_are_empty_not_template():
    got, notes = lo.run_loadout({}, None)
    assert got == {"items": (), "supports": (), "skills": ()} and len(notes) == 2


def _skill(card: str) -> str:
    return next(s for s, d in lo.hif_memory_skills().items() if f"まで、{card}使用後" in d)


def test_truncated_ability_text_still_maps_by_card_name():
    """12-25 选拔：长能力在回忆页被截成「…もっとみる」，「使用後」没读到，整条附魔丢了（本战也走这里）。"""
    ocr = "試験ごとに、以降1回まで、はじけるパッションスキルカード使用数追加+1・スキルもっとみる"
    assert lo.skills_from_abilities([ocr]) == [_skill("はじけるパッション")]
    # 属性词条 / 别的开场能力里没有考试附魔的字样：不认
    assert (
        lo.skills_from_abilities(["初期ダンス上昇+15", "ビジュアルパラメータボーナス+1.4%", "はじけるパッション"]) == []
    )


def _icon(name, value=1, unit="stack", type_=None):
    return {"type": type_, "name": name, "value": value, "unit": unit}


def test_start_skills_checked_against_first_screen():
    a, b = _skill("はじけるパッション"), _skill("存在感")
    screen = [_icon("指針解除", 0, "stack", "ProduceExamEffectType_ExamStanceReset"), _icon("はじけるパッション")]
    assert lo.start_skills((), screen, first=True)[0] == (a,)  # 方案里没有（没读到 / 没方案）：按画面补
    assert lo.start_skills((a,), screen, first=True) == ((a,), "")
    assert lo.start_skills((a, b), screen, first=True) == ((a, b), "")  # 画面少认出一个：不删
    got, why = lo.start_skills((b,), screen, first=True)  # 完全不同 = 手动换过回忆
    assert got == (a,) and "はじけるパッション" in why
    assert lo.start_skills((b,), [], first=True) == ((b,), "")  # 画面没认出：按方案
    # 还有没认出卡名的图标：可能就是方案里那个，不能判成方案过期
    assert set(lo.start_skills((b,), [*screen, _icon(None, None, "none")], first=True)[0]) == {a, b}


def test_start_skills_ignores_card_effects():
    """出过的持续效果卡在状态栏也用卡名图标（永久的没有次数、限时的是回合数），不是回忆附魔。"""
    assert lo.start_skills((), [_icon("はじけるパッション")], first=False)[0] == ()
    icons = [_icon("モチベ", None, "none"), _icon("デイドリーミング", 3, "turns"), _icon("第一印象", 50, "percent")]
    assert lo.start_skills((), icons, first=True)[0] == ()
