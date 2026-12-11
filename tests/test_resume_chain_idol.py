"""续打接上一段：调用方给的偶像卡和上一个没打完的任务不是同一张时，不接（12-10 审查）。

助手「接着打」12-10 起必带 --idol。游戏里手动开了别的偶像（12-09：上一段是广，游戏里是千奈），
要是还把 trace 接到广那局的基名后面，hif.Core 会从广的 trace 读回考完的场数、本战上下文，偶像对了局面却是别人的。"""

import json
import time

from hiro.cli import jobs

HIRO = "i_card-skin-shro-3-007"
CHINA = "i_card-skin-kcna-3-019"


def _prev_job(tmp_path, idol):
    jd = jobs.jobs_dir(tmp_path) / "20261208-120000-ab12"
    jd.mkdir(parents=True)
    prev = {"id": jd.name, "kind": "hif", "params": {"idol": idol, "mode": "qualify"}, "state": "stopped",
            "ended_at": time.time()}  # fmt: skip
    (jd / "job.json").write_text(json.dumps(prev), encoding="utf-8")
    traces = tmp_path / "work" / "traces"
    (traces / jd.name).mkdir(parents=True)
    return jd.name, traces


def test_resume_chain_skips_other_idol(tmp_path):
    _, traces = _prev_job(tmp_path, HIRO)
    out = jobs.resume_chain(jobs.jobs_dir(tmp_path), traces, "hif", {"command": "resume", "idol": CHINA})
    assert out == {}


def test_resume_chain_same_idol_still_chains(tmp_path):
    base, traces = _prev_job(tmp_path, HIRO)
    out = jobs.resume_chain(jobs.jobs_dir(tmp_path), traces, "hif", {"command": "resume", "idol": HIRO})
    assert out == {"trace": f"{base}-r1"}
