"""回忆编成按排行榜使用率排（用户 12-01：和支援卡一样按前 100 的使用率；千奈 H.I.F 两把选拔①都缺打分卡）。

千奈（全力型）以前按借来的强气表（いおん）选成 巻き返し / フルスロットル / 仕切り直し / アイドルになります，全是メンタル卡；
前 100 名带的是 羽ばたけ！95% / 積み重ね 87% / 全身全霊 83% / 仕切り直し 65%：打分卡靠回忆带进来。"""

from hiro.brain import formation_plan as fp
from hiro.brain import guides
from hiro.brain.formation import select_memories
from hiro.state.context import catalog

import pytest

CHINA = "i_card-kcna-3-019"
PLAN3 = "ProducePlanType_Plan3"
MAKIKAESHI, FULL_THROTTLE = "p_card-03-men-1_050", "p_card-03-men-2_112"
SHIKIRI, IDOL_NI = "p_card-00-men-3_005", "p_card-03-men-3_058"
TSUMIKASANE, TREND = "p_card-03-act-1_042", "p_card-03-act-2_082"
HABATAKE, ZENSHIN = "p_card-03-act-3_189", "p_card-03-act-3_065"


def _have_master() -> bool:
    try:
        catalog().one("IdolCard", CHINA)
        return True
    except Exception:  # noqa: BLE001  没下载主数据
        return False


needs_master = pytest.mark.skipif(
    not _have_master(), reason="需要主数据（scripts/setup.sh 下载）"
)  # 读攻略包的纯函数用例不挂，CI 也跑


def _m(i, card_id, **kw):
    return dict(id=i, card_id=card_id, upgrade=kw.pop("upgrade", 1), **kw)


# 千奈 12-01 的库存里和这件事有关的几份（都强化过）
INV = {
    "memories": [
        _m(1, MAKIKAESHI),
        _m(2, FULL_THROTTLE),
        _m(3, SHIKIRI),
        _m(4, IDOL_NI),
        _m(5, TSUMIKASANE),
        _m(6, TREND),
    ]
}
# 攻略包 stat.hif.i_card-kcna-3-019.formation.memory（排行榜前 100，11-18）
RANKING = [
    {"id": HABATAKE, "stat": {"share": 0.95, "upgraded": 0.989}},
    {"id": TSUMIKASANE, "stat": {"share": 0.87, "upgraded": 1.0}},
    {"id": ZENSHIN, "stat": {"share": 0.83, "upgraded": 0.988}},
    {"id": SHIKIRI, "stat": {"share": 0.65, "upgraded": 1.0}},
    {"id": "p_card-03-men-3_060", "stat": {"share": 0.25, "upgraded": 1.0}},
    {"id": IDOL_NI, "stat": {"share": 0.14, "upgraded": 0.929}},
    {"id": TREND, "stat": {"share": 0.07, "upgraded": 1.0}},
]
RATE = {r["id"]: r["stat"] for r in RANKING}


@pytest.fixture
def pack(monkeypatch):
    """攻略包里只有千奈 H.I.F 的回忆排行；HIRO_HIF_GUIDES（培育里按攻略做决定的开关）缺省关。"""
    monkeypatch.delenv("HIRO_HIF_GUIDES", raising=False)
    monkeypatch.delenv("HIRO_PLAN_GUIDES", raising=False)
    monkeypatch.delenv("HIRO_PLAN_METHOD", raising=False)
    monkeypatch.setattr(guides, "enabled", lambda: True)
    entry = guides.Entry({"id": f"stat.hif.{CHINA}.formation.memory", "kind": "stat", "scope": {"mode": "hif", "idol_card": CHINA},
                          "decision": "formation.memory", "evidence": [{"kind": "ranking", "mode": "hif", "n": 100}],
                          "content": {"prefer": RANKING, "avoid": []}})  # fmt: skip
    monkeypatch.setattr(guides, "entries", lambda mode: (entry,) if mode == "hif" else ())


@needs_master
def test_hif_plan_ranks_memories_by_usage_rate_without_hif_guides_switch(pack):
    """12-01 复现：HIRO_HIF_GUIDES 关着时方案完全没用回忆排行，按强气表选了 巻き返し / フルスロットル（前 100 里都没有）。"""
    plan = fp.build(CHINA, support_inventory=None, memory_inventory=INV, mode="produce-007")
    mem = plan["memory"]
    assert set(mem["cards"]) == {TSUMIKASANE, SHIKIRI, IDOL_NI, TREND}
    assert mem["method"] == "rate" and "这张偶像卡" in mem["share_source"]
    tsumi = next(c for c in mem["chosen"] if c["card_id"] == TSUMIKASANE)
    assert tsumi["share"] == 0.87 and any("87%" in w for w in tsumi["why"])
    # 对照攻略时也查到了排行（以前回忆一栏是空的）
    assert {r["id"] for r in plan["guide_check"]["formation.memory"]} >= {TSUMIKASANE, HABATAKE}
    text = fp.format_report(plan)
    assert "使用率排" in text and "排行榜 87%" in text and "社区配比" not in text


@needs_master
def test_guide_check_rate_wording(pack):
    """按使用率选时，「库存里有但没选」的提醒不再说「按估值没选」（这一步回忆的库存对照还没做，只看支援卡那条的措辞）。"""
    sup = {"own": [], "method": "rate"}
    inv = {"cards": [{"support_card_id": "s_card-3-0069"}]}
    entry = guides.Entry({"id": f"stat.hif.{CHINA}.formation.support", "kind": "stat", "scope": {"mode": "hif", "idol_card": CHINA},
                          "decision": "formation.support", "evidence": [{"kind": "ranking", "n": 100}],
                          "content": {"prefer": [{"id": "s_card-3-0069", "stat": {"share": 0.97}}], "avoid": []}})  # fmt: skip
    mem_entries = guides.entries("hif")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(guides, "entries", lambda mode: (*mem_entries, entry) if mode == "hif" else ())
        rate = fp.guide_check("produce-007", CHINA, sup, {"cards": []}, inv, None)
        value = fp.guide_check("produce-007", CHINA, dict(sup, method=None), {"cards": []}, inv, None)
    assert any("按推荐率 / SP 数量没选" in n for n in rate["notes"]) and not any("按估值" in n for n in rate["notes"])
    assert any("按估值没选" in n for n in value["notes"])


def test_ranking_stats_bad_entry_falls_back(monkeypatch):
    """攻略包条目坏了（stat 不是 dict）：读不到排行，出方案退回估值选法，不报错。"""
    monkeypatch.delenv("HIRO_PLAN_GUIDES", raising=False)
    monkeypatch.setattr(guides, "enabled", lambda: True)
    bad = guides.Entry({"id": "stat.hif.bad", "kind": "stat", "scope": {"mode": "hif", "idol_card": CHINA}, "decision": "formation.memory",
                        "evidence": [{"kind": "ranking", "n": 100}], "content": {"prefer": [{"id": TSUMIKASANE, "stat": [0.87]}]}})  # fmt: skip
    monkeypatch.setattr(guides, "entries", lambda mode: (bad,))
    assert guides.ranking_stats("hif", None, CHINA, "formation.memory") == ({}, "")


@needs_master
def test_rate_ranking_beats_profile_table_weights():
    r = select_memories(INV, plan=PLAN3, profile="anomaly_tsuyoki", rate=RATE)
    assert {c["card_id"] for c in r["chosen"]} == {TSUMIKASANE, SHIKIRI, IDOL_NI, TREND}
    assert [c["card_id"] for c in r["chosen"]][:2] == [TSUMIKASANE, SHIKIRI]  # 按使用率从高到低列
    assert not any("栏" in n for n in r["notes"])  # 流派表的 A / B 栏配比不再管（排行里的卡多半不在表里）


@needs_master
def test_off_ranking_cards_fill_remaining_slots_by_profile_table():
    """排行里的卡凑不满 4 张：剩下的按流派表补（巻き返し 96 > フルスロットル 88）。"""
    inv = {
        "memories": [
            _m(1, MAKIKAESHI),
            _m(2, FULL_THROTTLE),
            _m(3, SHIKIRI),
            _m(5, TSUMIKASANE),
            _m(7, "p_card-03-men-2_078"),
        ]
    }
    r = select_memories(inv, plan=PLAN3, profile="anomaly_tsuyoki", rate=RATE)
    ids = [c["card_id"] for c in r["chosen"]]
    assert ids[:2] == [TSUMIKASANE, SHIKIRI] and set(ids[2:]) == {MAKIKAESHI, FULL_THROTTLE}
    assert any("前 100 里没有" in w for w in r["chosen"][2]["why"])


@needs_master
def test_not_upgraded_copy_is_discounted_when_top_players_upgrade_it():
    """前排 100% 带強化过的 積み重ね：自己只有没强化的，按折扣后的使用率算；同卡有强化过的一份时选那份。"""
    only_plain = select_memories(
        {"memories": [_m(5, TSUMIKASANE, upgrade=0)]}, plan=PLAN3, profile="anomaly_tsuyoki", rate=RATE
    )
    c = only_plain["chosen"][0]
    assert c["share"] == 0.87 and c["share_eff"] < 0.87 and any("没强化" in w for w in c["why"])
    both = select_memories({"memories": [_m(5, TSUMIKASANE, upgrade=0), _m(8, TSUMIKASANE, upgrade=1)]}, plan=PLAN3,
                           profile="anomaly_tsuyoki", rate=RATE)  # fmt: skip
    assert both["chosen"][0]["id"] == 8


@needs_master
def test_unknown_upgrade_is_not_discounted():
    r = select_memories(
        {"memories": [_m(5, TSUMIKASANE, upgrade=None)]}, plan=PLAN3, profile="anomaly_tsuyoki", rate=RATE
    )
    assert r["chosen"][0]["share_eff"] == 0.87


@needs_master
def test_tiny_style_average_share_does_not_outrank_off_ranking_cards():
    """同流派平均里的 0.x%（没用这张卡的偶像算 0）不算进了排行：和排行外的卡一起按流派表排。"""
    rate = {SHIKIRI: {"share": 0.65}, TREND: {"share": 0.004}}
    inv = {"memories": [_m(1, MAKIKAESHI), _m(2, FULL_THROTTLE), _m(3, SHIKIRI), _m(6, TREND), _m(4, IDOL_NI)]}
    ids = [c["card_id"] for c in select_memories(inv, plan=PLAN3, profile="anomaly_tsuyoki", rate=rate)["chosen"]]
    assert (
        ids[0] == SHIKIRI and TREND not in ids
    )  # 巻き返し 96 / フルスロットル 88 / アイドルになります 72（流派表）在前


@needs_master
def test_rate_mode_keeps_ability_values_for_farm_list():
    """按使用率排时能力分只在组合打分里缩；值得刷的回忆照旧按原值判「有没有好能力」。"""
    ability = (
        "試験ごとに、以降2回まで、巻き返し使用後、スキルカード使用数追加+1"  # 强气表：巻き返し 再动 8 × 1.5 = 12 分
    )
    inv = {"memories": [_m(1, MAKIKAESHI, abilities=[ability])]}
    for r in (select_memories(inv, plan=PLAN3, profile="anomaly_tsuyoki"),
              select_memories(inv, plan=PLAN3, profile="anomaly_tsuyoki", rate=RATE)):  # fmt: skip
        wants = [w for f in r["farm"] if f["card_id"] == MAKIKAESHI for w in f["want"]]
        assert not any(w.startswith("HIF 能力") for w in wants)


@needs_master
def test_value_method_switch_keeps_old_selection(pack, monkeypatch):
    """HIRO_PLAN_METHOD=value：照旧按流派表 + 估值选（和支援卡同一个开关）；H.I.F 的攻略占比加分照旧受 HIRO_HIF_GUIDES 管，
    关着时一分不加，结果和不给攻略时完全一样。"""
    monkeypatch.setenv("HIRO_PLAN_METHOD", "value")
    mem = fp.build(CHINA, support_inventory=None, memory_inventory=INV, mode="produce-007")["memory"]
    assert mem.get("method") != "rate" and MAKIKAESHI in mem["cards"]
    assert fp.guide_shares("produce-007", CHINA, "formation.memory") == {}
    plain = fp.build(CHINA, support_inventory=None, memory_inventory=INV)["memory"]  # 不给模式 = 不查攻略
    assert [c["id"] for c in mem["chosen"]] == [c["id"] for c in plain["chosen"]]
    monkeypatch.setenv("HIRO_HIF_GUIDES", "1")  # 开了开关才加分（以前就是这样）
    assert fp.guide_shares("produce-007", CHINA, "formation.memory")[TSUMIKASANE] == 0.87


@needs_master
def test_without_ranking_falls_back_to_profile_table(monkeypatch):
    monkeypatch.setattr(guides, "enabled", lambda: True)
    monkeypatch.setattr(guides, "entries", lambda mode: ())
    mem = fp.build(CHINA, support_inventory=None, memory_inventory=INV, mode="produce-007")["memory"]
    assert mem.get("method") != "rate" and MAKIKAESHI in mem["cards"]


def test_ranking_stats_accepts_numeric_string_share(monkeypatch):
    """share 写成数字字符串（旧 support_rank 用 float() 能吃）：照收，不在下游 st["share"] 抛 KeyError。"""
    monkeypatch.delenv("HIRO_PLAN_GUIDES", raising=False)
    monkeypatch.setattr(guides, "enabled", lambda: True)
    monkeypatch.setattr(guides, "idol_traits", lambda idol: (None, None))
    e = guides.Entry({"id": "stat.hif.s", "kind": "stat", "scope": {"mode": "hif", "idol_card": CHINA}, "decision": "formation.memory",
                      "evidence": [{"kind": "ranking", "n": 100}],
                      "content": {"prefer": [{"id": TSUMIKASANE, "stat": {"share": "0.87", "upgraded": 1.0}},
                                             {"id": TREND, "stat": {"share": "n/a"}}]}})  # fmt: skip
    monkeypatch.setattr(guides, "entries", lambda mode: (e,))
    stats, _ = guides.ranking_stats("hif", None, CHINA, "formation.memory")
    assert stats == {TSUMIKASANE: {"share": 0.87, "upgraded": 1.0}}


@needs_master
def test_start_copy_beats_mid_copy_with_better_params():
    """排行里的卡多半不在流派表里、流派表不给它们算入手时机：同卡两份，中间试验后入手的那份词条更好也选开局入手的。"""
    da = ["ダンスパラメータボーナス+3.5%", "初期ダンス上昇+25"]
    inv = {"memories": [_m(1, TREND, timing="mid", param_texts=da), _m(2, TREND, timing="start")]}
    r = select_memories(inv, plan=PLAN3, profile="anomaly_tsuyoki", rate=RATE)
    assert r["chosen"][0]["id"] == 2
