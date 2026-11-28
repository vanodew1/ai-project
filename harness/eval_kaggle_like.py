"""Run `swegemma eval` with the context settings Kaggle's scoring script uses (HARNESS_README section 7.2):
events compaction (interval 15, overlap 2, token threshold 14336, retain 5) and context caching
(min 2048 tokens, ttl 1800 s, every 10). The public CLI leaves both off, so long runs overflow the
32k window at home but not on Kaggle. Usage: same arguments as `swegemma eval`.
"""
import sys

from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps.app import EventsCompactionConfig

from swegemma import cli, config

_orig_post_init = config.EvalConfig.__post_init__


def _post_init(self):
    if self.events_compaction_config is None:
        self.events_compaction_config = EventsCompactionConfig(
            compaction_interval=15, overlap_size=2, token_threshold=14336, event_retention_size=5)
    if self.context_cache_config is None:
        self.context_cache_config = ContextCacheConfig(min_tokens=2048, ttl_seconds=1800, cache_intervals=10)
    _orig_post_init(self)


config.EvalConfig.__post_init__ = _post_init

# Home-only: llama-server rejects the summary replies ("does not match the expected peg-gemma4 format") that
# Kaggle's vLLM accepts, and the error ends the whole run. On failure, write a plain summary instead: every
# command already run, with the first part of its result, so old turns can still be dropped from the context.
from google.adk.apps import llm_event_summarizer as _les
from google.adk.events.event import Event as _Event
from google.adk.events.event_actions import EventActions as _Actions, EventCompaction as _Compaction
from google.genai.types import Content as _Content, Part as _Part

_orig_summarize = _les.LlmEventSummarizer.maybe_summarize_events


def _plain_summary(events):
    lines = ["Summary of earlier steps (commands already run and what they returned):"]
    for ev in events:
        for part in (ev.content.parts if ev.content and ev.content.parts else []):
            if part.function_call:
                args = str(dict(part.function_call.args or {}))
                lines.append(f"- called {part.function_call.name} {args[:300]}")
            elif part.function_response:
                lines.append(f"  -> {str(part.function_response.response)[:300]}")
    return chr(10).join(lines)[-6000:]


async def _safe_summarize(self, *, events):
    try:
        return await _orig_summarize(self, events=events)
    except Exception as e:  # noqa: BLE001
        print(f"[eval_kaggle_like] model summary failed, using plain summary: {type(e).__name__}", flush=True)
        if not events:
            return None
        content = _Content(role="model", parts=[_Part(text=_plain_summary(events))])
        comp = _Compaction(start_timestamp=events[0].timestamp, end_timestamp=events[-1].timestamp,
                           compacted_content=content)
        return _Event(author="user", actions=_Actions(compaction=comp), invocation_id=_Event.new_id())


_les.LlmEventSummarizer.maybe_summarize_events = _safe_summarize
# Home-only: llama-server sometimes returns tool-call arguments that are not valid JSON; ADK then raises
# JSONDecodeError and the whole run ends. Ask the model again (up to 3 tries) instead.
import json as _json

from google.adk.models import lite_llm as _lite_llm

_orig_generate = _lite_llm.LiteLlm.generate_content_async


async def _retrying_generate(self, llm_request, stream=False):
    for attempt in range(3):
        try:
            async for resp in _orig_generate(self, llm_request, stream=stream):
                yield resp
            return
        except _json.JSONDecodeError as e:
            print(f"[eval_kaggle_like] bad tool-call JSON from the model, asking again ({attempt + 1}/3): {e}", flush=True)
            if attempt == 2:
                raise


_lite_llm.LiteLlm.generate_content_async = _retrying_generate

sys.exit(cli.main(sys.argv[1:]))
