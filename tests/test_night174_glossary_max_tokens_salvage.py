# -*- coding: utf-8 -*-
"""N174: 語釈专用 max_tokens（思考 token 不再挤爆 JSON）＋紧凑 JSON 提示词
＋截断时抢救已写完整的词条。

背景（2026-12-16 live 实测）：kundoku 强模型思考 token 计入
max_tokens=1024，語釈 JSON 两次在中途截断（char 214/66），
重试也救不回。修法：語釈 max_tokens 默认 4096（env 可覆盖）、
提示词要求 1 行紧凑 JSON、parse 全失败时抢救完整词条。
現代語訳仍走默认 1024，调用形状不变。
"""
import pytest

from backend import llm

GOOD_JSON = '[{"word":"夜久毛","reading":"やくも","meaning":"八重の雲"}]'
# live 实测形态：pretty JSON 写到第 3 条中间被截断
TRUNCATED_2 = (
    '[\n  {\n    "word": "夜久毛多都",\n    "reading": "やくもたつ",\n'
    '    "meaning": "「八雲立つ」と書き、「出雲」にかかる枕詞。"\n  },\n'
    '  {\n    "word": "伊豆毛",\n    "reading": "いずも",\n'
    '    "meaning": "「出雲」と書き、地名。"\n  },\n'
    '  {\n    "word": "夜幣賀岐",\n    "reading": "やえがき",\n'
    '    "meaning": "「八重垣」と書き、幾重にも重なった'
)
TRUNCATED_1 = (
    '[\n  {\n    "word": "夜久毛多都",\n    "reading": "やくもたつ",\n'
    '    "meaning": "「八雲立つ」。出'
)
TRUNCATED_0 = '[{"word": "夜久毛多都", "reading": "やくもたつ", "meaning": "「八雲'


@pytest.fixture
def fake_chat(monkeypatch):
    calls = []

    def install(responses):
        queue = list(responses)

        def fake_request(base_url, model, api_key, messages, timeout=60, max_tokens=None):
            calls.append((model, timeout, max_tokens))
            return queue.pop(0)

        monkeypatch.setattr(llm, "_chat_request", fake_request)
        return calls

    monkeypatch.setenv("KANBUN_LLM_API_KEY", "test-key")
    monkeypatch.setenv("KANBUN_LLM_MODEL", "race")
    monkeypatch.delenv("KANBUN_LLM_HENTAI_MODEL", raising=False)
    monkeypatch.delenv("KANBUN_LLM_GLOSSARY_MAX_TOKENS", raising=False)
    llm._daily_guardrail_state["count"] = 0
    return install


def test_glossary_max_tokens_default_4096(fake_chat):
    calls = fake_chat([GOOD_JSON])
    out = llm.glossary("夜久毛多都", "")
    assert out[0]["word"] == "夜久毛"
    assert calls == [("race", 60, 4096)]


def test_glossary_max_tokens_env_override(fake_chat, monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_GLOSSARY_MAX_TOKENS", "2048")
    calls = fake_chat([GOOD_JSON])
    llm.glossary("夜久毛多都", "")
    assert calls == [("race", 60, 2048)]


def test_glossary_max_tokens_invalid_env_falls_back(fake_chat, monkeypatch):
    monkeypatch.setenv("KANBUN_LLM_GLOSSARY_MAX_TOKENS", "abc")
    calls = fake_chat([GOOD_JSON])
    llm.glossary("夜久毛多都", "")
    assert calls == [("race", 60, 4096)]


def test_modern_translate_keeps_default_max_tokens(fake_chat):
    calls = fake_chat(["訳文"])
    assert llm.modern_translate("学而時習之", "学びて時に之を習ふ") == "訳文"
    # max_tokens=None 表示不透传，_chat_request 用默认 1024
    assert calls == [("race", 60, None)]


def test_hentai_glossary_carries_override_timeout_and_max_tokens(fake_chat):
    calls = fake_chat([GOOD_JSON])
    llm.glossary("夜久毛多都", "", input_mode="hentai")
    assert calls == [("kundoku", 120, 4096)]


def test_salvage_returns_most_complete_attempt(fake_chat):
    calls = fake_chat([TRUNCATED_2, TRUNCATED_1])
    out = llm.glossary("夜久毛多都伊豆毛夜幣賀岐", "", input_mode="hentai")
    assert [e["word"] for e in out] == ["夜久毛多都", "伊豆毛"]
    assert out[1]["reading"] == "いずも"
    assert len(calls) == 2


def test_salvage_empty_still_returns_error_item(fake_chat):
    fake_chat([TRUNCATED_0, TRUNCATED_0])
    out = llm.glossary("夜久毛多都", "", input_mode="hentai")
    # N193: salvage 空でも詞庫 hits に退化、エラー項目にはならない
    assert out and all(h.get("source") != "llm-error" for h in out)


def test_glossary_templates_require_compact_json():
    for tpl in (llm.GLOSSARY_PROMPT_TEMPLATE,
                llm.GLOSSARY_PROMPT_TEMPLATE_KANA,
                llm.GLOSSARY_PROMPT_TEMPLATE_HENTAI):
        assert "コンパクトJSON" in tpl
