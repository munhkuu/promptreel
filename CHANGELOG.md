# Changelog

## 0.1.0 (2026-11-28)

First release.

- `promptreel "topic"`: script, scene plan, voice, build and render to a 1080×1920 MP4 in `out/<slug>/`.
- Each stage is also its own command (`script`, `plan`, `voice`, `build`, `render`), so you can edit files in between.
- Text backends: Anthropic API (default `claude-sonnet-5-5`), any OpenAI-compatible endpoint (Ollama, LM Studio, vLLM), the `claude` CLI, or your own script with `--script`.
- Scene plans are validated against a JSON Schema; bad JSON gets one retry with the errors, then a clear error message.
- Voices: Kokoro (free, local, default) or ElevenLabs with your own key. Word timings drive karaoke captions and shot cuts.
- Blocky 3D runtime (Three.js): rounded characters, 8 settings, busy set dressing with background extras, 8 animals, 19 props, 7 framings, 7 camera moves, 10 effects.
- Audio rules as config defaults: narration never sped up, music 12 dB under the voice, sound effects at least 18 dB under and at least 8 s apart, no beds over speech, soft dips at cuts.
- Generated music and sound effects (no samples, nothing to license).
- `promptreel doctor` checks ffmpeg, Node, HyperFrames, Kokoro and API keys; `promptreel levels` measures a rendered file.
