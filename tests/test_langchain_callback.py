from __future__ import annotations

import os
import tempfile


def test_langchain_callback(monkeypatch):
    tmp = tempfile.mkdtemp()
    monkeypatch.setenv("GIUGGIAI_METER_DB", os.path.join(tmp, "usage.db"))

    import giuggiai_meter as gm
    from examples.langchain_callback import GiuggiaiMeterCallback

    class DummyLLMResult:
        def __init__(self):
            self.llm_output = {"token_usage": {"prompt_tokens": 100, "completion_tokens": 25}, "model_name": "gpt-4o"}
            self.generations = []

    handler = GiuggiaiMeterCallback(project="test-proj", agent="test-agent")
    handler.on_llm_end(DummyLLMResult())

    with gm.connect() as c:
        row = c.execute("SELECT slug, source, input_tokens, output_tokens, model FROM usage").fetchone()
    assert row is not None
    assert row[0] == "test-proj"
    assert row[1] == "test-agent"
    assert row[2] == 100
    assert row[3] == 25
    assert row[4] == "gpt-4o"
