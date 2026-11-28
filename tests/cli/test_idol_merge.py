"""偶像卡入库：只会多不会少（用户 11-28：一次扫描只读了 28 张，整份盖掉 99 张，编成页只剩这 28 张）。"""

from hiro.cli.cmd_info import import_inventory
from hiro.cli.store import open_store


def _inv(*cards):
    return {"scanned_at": "2026-11-28 00:00:00", "complete": True,
            "idols": [{"title": t, "character": c, "idol_card_id": i} for t, c, i in cards]}  # fmt: skip


def test_rescan_keeps_cards_it_missed(hiro_home):
    hiro_home.mkdir(parents=True, exist_ok=True)
    import_inventory(
        "idols", _inv(("A", "有村麻央", "i_card-amao-3-000"), ("B", "篠澤広", "i_card-shro-3-007")), "scan:1"
    )
    r = import_inventory("idols", _inv(("標", "有村麻央", "i_card-amao-3-018")), "scan:2")
    assert r["count"] == 3
    _meta, rows = open_store().latest("idols")
    assert [x["id"] for x in rows] == ["i_card-amao-3-018", "i_card-amao-3-000", "i_card-shro-3-007"]
    # 同一张卡再扫到：不重复
    assert import_inventory("idols", _inv(("A", "有村麻央", "i_card-amao-3-000")), "scan:3")["count"] == 3
