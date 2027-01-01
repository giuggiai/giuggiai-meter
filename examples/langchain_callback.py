"""Record LangChain LLM calls using a custom BaseCallbackHandler.

    pip install langchain-core giuggiai-meter
    python examples/langchain_callback.py
"""
import os
import tempfile

tmp = tempfile.mkdtemp()
os.environ["GIUGGIAI_METER_DB"] = os.path.join(tmp, "usage.db")

import giuggiai_meter as gm
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult


class GiuggiaiMeterCallback(BaseCallbackHandler):
    """LangChain callback handler that records LLM token usage into giuggiai-meter."""

    def __init__(self, project: str, agent: str | None = None):
        self.project = project
        self.agent = agent

    def on_llm_end(self, response: LLMResult, **kwargs) -> None:
        # Pass llm_output token usage or the response to giuggiai_meter
        llm_output = getattr(response, "llm_output", None) or {}
        if isinstance(llm_output, dict) and "token_usage" in llm_output:
            usage = llm_output["token_usage"]
            gm.log_usage(
                self.project,
                model=llm_output.get("model_name"),
                input_tokens=usage.get("prompt_tokens", 0),
                output_tokens=usage.get("completion_tokens", 0),
                source=self.agent,
            )
        else:
            gm.log_response(self.project, response, source=self.agent)


if __name__ == "__main__":
    handler = GiuggiaiMeterCallback(project="langchain-bot", agent="writer")
    # Simulate an LLMResult with token usage to run without network or actual LangChain LLMs
    fake_result = LLMResult(
        generations=[],
        llm_output={"token_usage": {"prompt_tokens": 150, "completion_tokens": 50}, "model_name": "gpt-4o"},
    )
    handler.on_llm_end(fake_result)
    print("Successfully recorded LangChain call via callback handler!")
