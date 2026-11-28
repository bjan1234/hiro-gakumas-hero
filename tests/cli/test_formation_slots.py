"""hiro plan slots：编成登记（用户 11-28）。"""

import json

from hiro.brain import formation_names as fn


def test_plan_slots_cli(run_cli, hiro_home):
    from hiro.cli import paths

    root = paths.plan_path(hiro_home).parent
    root.mkdir(parents=True, exist_ok=True)
    fn.record_written(root, "hif", "support", 18, {"idol": {"idol_card_id": "i_card-shro-3-007"}, "support": {"own": []}},
                      name="Hiro HIF Da", game_name=None)  # fmt: skip
    (root / "formation-slots.json").write_text(json.dumps({"hif": {"memory": [4]}}), encoding="utf-8")
    code, env = run_cli("plan", "slots", "--mode", "hif")
    assert code == 0, env
    d = env["data"]
    assert d["support"][0]["name"] == "Hiro HIF Da" and d["support"][0]["idol_name"]
    assert d["memory"] == [{"set": 4, "state": "program", "source": "program"}]


def test_write_formation_passes_name_and_rejects_bad(run_cli):
    from pathlib import Path

    from hiro.cli.jobs import KINDS

    k = KINDS["write-formation"]
    argv = k.argv({"scenario": "hif", "name": "Hiro HIF Da"}, Path("."))
    assert argv[-2:] == ["--name", "Hiro HIF Da"]
    assert "编成名改成「Hiro HIF Da」" in k.summary({"scenario": "hif", "name": "Hiro HIF Da"})
    assert "顺便起编成名" in k.summary({"scenario": "hif"})
    _code, env = run_cli("run", "start", "write-formation", "--scenario", "hif", "--name", "広 HIF")
    assert (env["ok"] is False and "中文" in env["error"]["message"]) or env["error"]["code"] in ("no_plan", "bad_args")
