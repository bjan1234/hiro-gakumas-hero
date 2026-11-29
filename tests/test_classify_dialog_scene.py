"""模板没认出的饮料溢出 / 報酬スキップ 弹窗：OCR 认出弹窗种类时判成同一页（11-29 DMM 540x960：标题模板 0.53，判成 DIALOG 停机）。"""

from hiro.vision import classify, pages

import numpy as np
import pytest


@pytest.mark.parametrize(
    ("kind", "danger", "want"),
    [
        ("pdrink_max", False, "PDRINK_MAX"),
        ("reward_skip", False, "PDRINK_MAX_CONFIRM"),
        ("pdrink_max", True, "DIALOG"),  # 危险弹窗照旧是 DIALOG（只点キャンセル）
        ("other", False, "DIALOG"),
    ],
)
def test_dialog_kind_maps_to_scene(monkeypatch, kind, danger, want):
    fields = {"kind": kind, "title": "Pドリンク所持上限", "body": "", "danger": danger, "y": 111}
    monkeypatch.setattr(classify, "template_scene", lambda img: None)
    monkeypatch.setattr(classify, "selecting_dialog", lambda img: None)
    monkeypatch.setattr(classify, "at_home", lambda img: False)
    monkeypatch.setattr(pages, "classify_page", lambda img: ("DIALOG", fields))
    hit = classify.classify_scene(np.zeros((1280, 720, 3), np.uint8))
    assert hit.name == want
    assert hit.fields == fields
