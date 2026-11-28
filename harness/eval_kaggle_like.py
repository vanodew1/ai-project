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
sys.exit(cli.main(sys.argv[1:]))
