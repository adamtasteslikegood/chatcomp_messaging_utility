"""Per-request timing and usage, independent of transport."""

import json
import math
import time
from dataclasses import asdict, dataclass, field


@dataclass
class TurnMetrics:
    model: str
    endpoint: str
    stream: bool
    ttft_ms: int | None = None
    stream_ms: int | None = None
    total_ms: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    usage_source: str = "estimated"
    error: str | None = None
    _start: float = field(default_factory=time.monotonic)

    def token(self):
        elapsed = self._elapsed()
        if self.ttft_ms is None:
            self.ttft_ms = elapsed
        self.stream_ms = elapsed - self.ttft_ms

    def finish(self, messages, content, usage):
        self.total_ms = self._elapsed()
        counts = [getattr(usage, key, None) for key in ("prompt_tokens", "completion_tokens", "total_tokens")]
        if all(isinstance(n, int) and n >= 0 for n in counts):
            self.prompt_tokens, self.completion_tokens, self.total_tokens = counts
            self.usage_source = "provider"
        else:
            self.prompt_tokens = math.ceil(len(json.dumps(messages, ensure_ascii=False)) / 4)
            self.completion_tokens = math.ceil(len(content) / 4)
            self.total_tokens = self.prompt_tokens + self.completion_tokens

    def data(self):
        result = asdict(self)
        result.pop("_start")
        return result

    def output(self, content, session_id):
        data = self.data()
        usage = {k: v for k, v in data.items() if k.endswith("_tokens")}
        usage["source"] = self.usage_source
        return {
            "content": content,
            "session_id": session_id,
            "usage": usage,
            "metrics": {k: v for k, v in data.items() if k.endswith("_ms")},
        }

    def summary(self):
        times = f"TTFT {self.ttft_ms} ms · stream {self.stream_ms} ms · " if self.ttft_ms is not None else ""
        return (
            f"{times}total {self.total_ms} ms · {self.prompt_tokens} in + "
            f"{self.completion_tokens} out = {self.total_tokens} tokens ({self.usage_source})"
        )

    def _elapsed(self):
        return round((time.monotonic() - self._start) * 1000)
