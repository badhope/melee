"""v2.6.0 质量审计回归：生态替换与公共逻辑抽取后的关键契约。

每条用例都对应本轮改动前会失败的边界：旧 scrypt 哈希升级、共享模型协议、
BeautifulSoup 标题解析、wcwidth 组合字符、按来源查重委托与座位制弃权。
"""

from __future__ import annotations

import base64
import hashlib
import json
import sqlite3

import pytest

from services.match import accounts, archive, live_episode, portable, textfit
from services.match.engine.base import Move
from services.match.engine.clobber import Clobber
from services.match.engine.web_coding import _title_of
from services.match.model_wire import (
    WireError,
    anthropic_request,
    decode_reply,
    gemini_request,
    openai_request,
)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _legacy_scrypt_hash(password: str) -> str:
    salt = b"audit-salt-000001"
    n, r, p = 2**14, 8, 1
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=64 * 1024 * 1024, dklen=32
    )
    return f"scrypt${n}${r}${p}${_b64(salt)}${_b64(digest)}"


def test_legacy_scrypt_login_upgrades_to_argon2id(tmp_path):
    db = tmp_path / "accounts.db"
    user = accounts.register_account(db, username="LegacyUser", email="legacy@example.com", password="secret123")
    legacy = _legacy_scrypt_hash("secret123")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE users SET password_hash = ? WHERE user_id = ?", (legacy, user["userId"]))
    conn.commit()
    conn.close()

    assert accounts.verify_password("secret123", legacy)
    assert not accounts.verify_password("wrong", legacy)
    assert accounts.authenticate_account(db, "legacyuser", "wrong") is None

    assert accounts.authenticate_account(db, "legacyuser", "secret123")["userId"] == user["userId"]
    conn = sqlite3.connect(db)
    upgraded = conn.execute("SELECT password_hash FROM users WHERE user_id = ?", (user["userId"],)).fetchone()[0]
    conn.close()
    assert upgraded.startswith("$argon2id$")
    assert accounts.verify_password("secret123", upgraded)
    assert not accounts.verify_password("secret123", "scrypt$bad")


def test_model_wire_builds_all_three_protocol_requests():
    messages = [
        {"role": "system", "content": "sys one"},
        {"role": "system", "content": "sys two"},
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "hi"},
        {"role": "tool", "content": "ignored"},
    ]
    oa = openai_request(model="m", messages=messages, max_tokens=100, temperature=0.2)
    assert oa["model"] == "m" and oa["max_tokens"] == 100 and oa["temperature"] == 0.2
    assert oa["messages"] == messages

    an = anthropic_request(
        model="m", messages=messages, max_tokens=100, temperature=0.2, top_p=0.9, stop=["END"]
    )
    assert an["system"] == "sys one\n\nsys two"
    assert an["messages"] == [{"role": "user", "content": "hello"}, {"role": "assistant", "content": "hi"}]
    assert an["stop_sequences"] == ["END"] and an["top_p"] == 0.9
    only_system = anthropic_request(
        model="m", messages=[{"role": "system", "content": "only"}], max_tokens=10, temperature=0.0
    )
    assert only_system["messages"] == [{"role": "user", "content": ""}]
    assert only_system["system"] == "only"

    gm = gemini_request(
        model="m", messages=messages, max_tokens=100, temperature=0.2, top_p=0.8, stop=["STOP"]
    )
    assert gm["contents"] == [
        {"role": "user", "parts": [{"text": "hello"}]},
        {"role": "model", "parts": [{"text": "hi"}]},
    ]
    assert gm["systemInstruction"] == {"parts": [{"text": "sys one\n\nsys two"}]}
    assert gm["generationConfig"]["maxOutputTokens"] == 100
    assert gm["generationConfig"]["topP"] == 0.8
    assert gm["generationConfig"]["stopSequences"] == ["STOP"]
    empty = gemini_request(model="m", messages=[], max_tokens=5, temperature=0.0)
    assert empty["contents"] == [{"role": "user", "parts": [{"text": ""}]}]
    assert "systemInstruction" not in empty


def test_model_wire_decodes_usage_and_separates_thinking():
    openai = decode_reply(
        "openai",
        {
            "choices": [{"message": {"content": [{"type": "text", "text": "答"}, {"text": "案"}]}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
        },
    )
    assert (openai.text, openai.input_tokens, openai.output_tokens, openai.total_tokens) == ("答案", 7, 3, 10)

    anthropic = decode_reply(
        "anthropic",
        {
            "content": [
                {"type": "thinking", "thinking": " 想一想 "},
                {"type": "text", "text": "最终"},
                {"type": "tool_use", "id": "x"},
            ],
            "usage": {"input_tokens": 11, "output_tokens": 4},
        },
    )
    assert anthropic.text == "最终" and anthropic.thinking == "想一想"
    assert anthropic.total_tokens == 15

    gemini = decode_reply(
        "gemini",
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "思考", "thought": True},
                            {"text": "正文"},
                        ]
                    }
                }
            ],
            "usageMetadata": {"promptTokenCount": 9, "candidatesTokenCount": 2, "totalTokenCount": 11},
        },
    )
    assert gemini.text == "正文" and gemini.thinking == "思考"
    assert (gemini.input_tokens, gemini.output_tokens, gemini.total_tokens) == (9, 2, 11)

    no_total = decode_reply(
        "gemini",
        {"candidates": [{"content": {"parts": [{"text": "ok"}]}}], "usageMetadata": {"promptTokenCount": 2, "candidatesTokenCount": 3}},
    )
    assert no_total.total_tokens == 5
    assert decode_reply("gemini", {}, strict=False).text == ""
    with pytest.raises(WireError, match="缺少 candidates"):
        decode_reply("gemini", {}, strict=True)
    with pytest.raises(WireError, match="缺少 choices"):
        decode_reply("openai", {}, strict=True)
    with pytest.raises(WireError, match="不支持"):
        decode_reply("unknown", {})


def test_html_title_uses_dom_and_decodes_entities():
    html = "<html><head><title> 晨<em>雾</em> &amp; 咖啡 </title></head><body><h1>备用</h1></body></html>"
    assert _title_of(html, "fallback") == "晨 雾 & 咖啡"
    assert _title_of("<html><head><title>   </title></head><body><h1><span>主</span>标题</h1></body></html>", "fb") == "主 标题"
    assert _title_of("<p>没有标题</p>", "fallback") == "fallback"
    assert len(_title_of("<title>" + "长" * 100 + "</title>", "fb")) == 80


def test_textfit_wcwidth_handles_combining_and_empty_input():
    assert textfit.wrap_text("你好世界", 2, wide=True) == ["你好", "世界"]
    # 组合重音宽度为 0，不能把 "a\u0301b" 拆成两行（旧的 ord 判定会拆）。
    assert textfit.wrap_text("a\u0301b", 1, wide=True) == ["a\u0301b"]
    assert textfit.wrap_text("", 4) == [""]
    assert textfit.wrap_text("一\n二", 10, wide=True, flatten=True) == ["一 二"]


def test_find_by_source_and_delegates(tmp_path):
    db = tmp_path / "archive.db"
    archive._ensure(db)
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO matches (match_id, game, seed, players, created_at, source, source_id) VALUES (?,?,?,?,?,?,?)",
        ("m_live_1", "othello", 1, json.dumps(["a", "b"]), "2026-01-01T00:00:00Z", "live", "ep-1"),
    )
    conn.execute(
        "INSERT INTO matches (match_id, game, seed, players, created_at, source, source_id) VALUES (?,?,?,?,?,?,?)",
        ("m_import_1", "othello", 2, json.dumps(["a", "b"]), "2026-01-01T00:00:00Z", "import", "imp-1"),
    )
    conn.commit()
    conn.close()

    assert archive.find_by_source(db, "live", "ep-1") == "m_live_1"
    assert archive.find_by_source(db, "import", "imp-1") == "m_import_1"
    assert archive.find_by_source(db, "live", "missing") is None
    assert archive.find_by_source(db, "live", "") is None
    assert live_episode.find_live_match(db, "live", "ep-1") == "m_live_1"
    assert portable.find_imported(db, "import", "imp-1") == "m_import_1"
    assert portable.find_imported(db, "import", "") is None


def test_seat_game_mixin_forfeit_is_shared_and_pure():
    game = Clobber()
    state = game.init(0, ["alice", "bob"], {})
    assert game.current_player(state) == "alice"
    assert game._seat_of(state, "bob") == 1

    result = game.apply(state, "alice", Move(kind="forfeit", value=""))
    assert result.legal and result.next_state is not None
    assert result.next_state["finished"] is True
    assert result.next_state["winner"] == "bob"
    assert result.next_state["endReason"] == "弃权"
    assert result.next_state["winnerSeat"] == 1
    assert result.effects[0].kind == "forfeit" and result.effects[0].detail == {"by": "alice"}
    # apply 不修改旧 state（mixin 用 deepcopy）。
    assert state["finished"] is False and state["winner"] is None
    assert game.current_player(result.next_state) is None
