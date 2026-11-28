"""公开游戏图只补新卡（hiro.game_images_update）：只写本地没有的、md5 对上的；一天查一次；补图目录排在原目录后。"""

import hashlib
import io
import json
import zipfile

import pytest

from hiro import game_images_update as gu

pytestmark = pytest.mark.synthetic


def _zip(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
    return buf.getvalue()


@pytest.fixture
def env(tmp_path, monkeypatch):
    base = tmp_path / "game_data"
    (base / "idol_cards").mkdir(parents=True)
    (base / "idol_cards" / "old_0.png").write_bytes(b"pinned")
    monkeypatch.setenv("HIRO_KAA_GAME_DATA", str(base))
    monkeypatch.delenv("HIRO_GAME_DATA_EXTRA", raising=False)
    return base


def _fake_get(files, md5s, calls):
    rel = [
        {"tag_name": "data-old", "published_at": "2026-11-16T00:00:00Z", "assets": []},
        {
            "tag_name": "data-new",
            "published_at": "2026-11-27T00:00:00Z",
            "assets": [
                {"name": "manifest.json", "browser_download_url": "M"},
                {"name": "idol_cards.zip", "browser_download_url": "Z"},
            ],
        },
    ]
    manifest = {"files": {f"idol_cards/{n}": {"md5": m} for n, m in md5s.items()}}

    def get(url, timeout=60):
        calls.append(url)
        return {gu.API: json.dumps(rel).encode(), "M": json.dumps(manifest).encode(), "Z": _zip(files)}[url]

    return get


def test_adds_only_missing_and_verified(env):
    files = {"idol_cards/old_0.png": b"NEW EXPORT", "new_0.png": b"new card", "bad_0.png": b"tampered"}
    md5s = {
        "old_0.png": hashlib.md5(b"NEW EXPORT").hexdigest(),
        "new_0.png": hashlib.md5(b"new card").hexdigest(),
        "bad_0.png": hashlib.md5(b"original").hexdigest(),
    }
    calls = []
    res = gu.update(get=_fake_get(files, md5s, calls), now=lambda: 1e9)
    extra = env.parent / "game_data_extra" / "idol_cards"
    assert res["tag"] == "data-new" and res["added"] == {"idol_cards": ["new_0.png"]}
    assert (extra / "new_0.png").read_bytes() == b"new card"
    assert not (extra / "bad_0.png").exists()  # md5 对不上不写
    assert (env / "idol_cards" / "old_0.png").read_bytes() == b"pinned"  # 钉住的旧图不动
    # 一天内不再查；过了一天、上游没换版本也不再下包
    calls.clear()
    assert gu.update(get=_fake_get(files, md5s, calls), now=lambda: 1e9 + 100)["checked"] is False and calls == []
    gu.update(get=_fake_get(files, md5s, calls), now=lambda: 1e9 + gu.CHECK_EVERY_S + 1)
    assert calls == [gu.API]


def test_idol_db_reads_extra_after_pinned(env, monkeypatch):
    import cv2
    import numpy as np

    from hiro.defaults.assets import PublicAssetSource
    from hiro.vision import idols

    img = np.zeros((40, 30, 3), np.uint8)
    cv2.imwrite(str(env / "idol_cards" / "i_card-skin-aaaa-1-000_0.png"), img)
    extra = env.parent / "game_data_extra" / "idol_cards"
    extra.mkdir(parents=True)
    for n in ("i_card-skin-aaaa-1-000_0.png", "i_card-skin-bbbb-3-018_0.png"):
        cv2.imwrite(str(extra / n), img + 50)
    src = PublicAssetSource(kaa_game_data=env)
    monkeypatch.setattr("hiro.plugins.get", lambda kind: src)
    idols._db.cache_clear()
    try:
        keys, _ = idols._db()
        assert sorted(keys) == ["i_card-skin-aaaa-1-000_0.png", "i_card-skin-bbbb-3-018_0.png"]
        assert idols.query(img)[1] < 1e-6  # 同名的用原目录那张
    finally:
        idols._db.cache_clear()
