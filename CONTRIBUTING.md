# Contributing

Thanks for helping. Small, focused pull requests are easiest to review.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,kokoro]"
ruff check . && pytest -q -m "not e2e"   # fast checks
pytest -q -m e2e                          # renders a 5 s clip (needs Node 18+, a few minutes)
```

- **New props, animals, settings, actions, camera moves:** add them to `promptreel/assets/lib/reel.js` *and* to the enums in `promptreel/plan.py`, so the LLM is allowed to use them. Every frame must be a pure function of time (no `Math.random`, no clocks).
- **Audio:** the rules in `config.py` (voice never sped up, music about 12 dB under, sound effects at least 18 dB under and sparse, no beds over speech) are the point of the project. Changes that weaken the defaults won't be merged.
- **Assets:** only add sounds, fonts or images you can license for redistribution, and list them in `CREDITS.md`.
- **No scraping** of other creators' videos or accounts.
