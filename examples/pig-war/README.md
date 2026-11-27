# Demo: the Pig War of 1859

The script and scene plan behind `docs/demo.mp4`, written by Claude through `promptreel ... --llm claude-cli`.

Rebuild it yourself (no LLM needed):

```bash
mkdir -p out/pig-war && cp examples/pig-war/* out/pig-war/
echo '{"topic": "The Pig War of 1859", "seconds": 50, "voice": "kokoro:am_michael", "slug": "pig-war"}' > out/pig-war/meta.json
promptreel voice out/pig-war && promptreel build out/pig-war && promptreel render out/pig-war
```
