#!/usr/bin/env python3
"""
Tests for optional model options (think / num_ctx).

Verifies:
- Options are forwarded to the processor when configured
- No options are sent when unconfigured (existing behaviour unchanged)
- A generation failure with options retries once without them
- Processors that reject the kwargs (non-Ollama) degrade gracefully
- Factory reads/validates text_think and text_num_ctx from .config.json
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import logging
logging.disable(logging.CRITICAL)

from src.ai_client.domain_text_processor import DomainTextProcessor

GOOD_JSON = (
    '{"title": "Some Headline", "summary": "A factual summary sentence.", '
    '"is_clickbait": false, "is_ad": false}'
)


class RecordingProcessor:
    """Records the kwargs of every generate() call."""

    def __init__(self, behaviour="ok"):
        self.behaviour = behaviour
        self.calls = []

    def generate(self, prompt, system_prompt=None, temperature=0.7, max_tokens=None, **kwargs):
        self.calls.append(kwargs)
        if self.behaviour == "fail_with_options" and kwargs:
            return None
        if self.behaviour == "reject_kwargs" and kwargs:
            raise TypeError("unexpected keyword argument 'think'")
        return GOOD_JSON


def main():
    failures = 0

    def check(name, actual, expected):
        nonlocal failures
        ok = actual == expected
        if not ok:
            failures += 1
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
        if not ok:
            print(f"  expected: {expected!r}")
            print(f"  actual:   {actual!r}")

    # 1. Options forwarded when configured
    proc = RecordingProcessor()
    d = DomainTextProcessor(proc, enable_ad_detection=True,
                            model_options={"think": False, "num_ctx": 8192})
    result = d.generate_summary_single_call("Article text.", title="T")
    check("summary generated with options", result is not None, True)
    check("options forwarded to first call", proc.calls[0],
          {"think": False, "num_ctx": 8192})
    check("title generation also carries options",
          any(c == {"think": False, "num_ctx": 8192} for c in proc.calls), True)

    # 2. No options -> nothing extra sent (backward compatible)
    proc = RecordingProcessor()
    d = DomainTextProcessor(proc, enable_ad_detection=True)
    d.generate_summary_single_call("Article text.", title="T")
    check("no options when unconfigured", all(c == {} for c in proc.calls), True)

    # 3. Failure with options -> automatic retry without them, article survives
    proc = RecordingProcessor(behaviour="fail_with_options")
    d = DomainTextProcessor(proc, enable_ad_detection=True,
                            model_options={"think": False})
    result = d.generate_summary_single_call("Article text.", title="T")
    check("retry without options rescues the article", result is not None, True)
    check("first call had options", proc.calls[0], {"think": False})
    check("retry had no options", proc.calls[1], {})

    # 4. Processor rejects kwargs (e.g. non-Ollama provider) -> graceful
    proc = RecordingProcessor(behaviour="reject_kwargs")
    d = DomainTextProcessor(proc, enable_ad_detection=True,
                            model_options={"num_ctx": 8192})
    result = d.generate_summary_single_call("Article text.", title="T")
    check("TypeError from kwargs tolerated", result is not None, True)

    # 5. Factory reads and validates config values
    import src.ai_client.factory as f
    real = f._load_user_config
    try:
        base = {
            'ai_provider': 'ollama', 'ollama_base_url': 'http://localhost:11434',
            'text_model': 'm', 'request_timeout': 100,
            'enable_ad_detection': True,
        }
        f._load_user_config = lambda: dict(base, text_think=False, text_num_ctx=8192)
        _, dp, _ = f.create_ai_client()
        check("factory forwards think=False + num_ctx",
              dp.model_options, {"think": False, "num_ctx": 8192})

        f._load_user_config = lambda: dict(base, text_num_ctx=12)
        _, dp2, _ = f.create_ai_client()
        check("factory ignores too-small num_ctx", dp2.model_options, {})

        f._load_user_config = lambda: dict(base)
        _, dp3, _ = f.create_ai_client()
        check("factory default: no options", dp3.model_options, {})
    finally:
        f._load_user_config = real

    print()
    if failures:
        print(f"{failures} test(s) FAILED")
        raise SystemExit(1)
    print("All model-option tests passed!")


if __name__ == "__main__":
    main()