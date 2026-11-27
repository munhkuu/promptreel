# Credits and licences

promptreel's own code is MIT (see [LICENSE](LICENSE)). It ships or uses these third-party parts:

| Part | What it does here | Licence | Shipped in this repo? | Source |
| --- | --- | --- | --- | --- |
| Three.js r170 (`promptreel/assets/lib/three.module.min.js`) | 3D rendering of the blocky set | MIT (header kept in the file) | yes | https://github.com/mrdoob/three.js |
| HyperFrames | turns the HTML composition into an MP4 with headless Chrome | Apache-2.0 | no, fetched by `npx hyperframes@0.9.102` | https://github.com/heygen-com/hyperframes |
| GSAP 3 | caption, title and fade timing inside the composition | GSAP Standard "No Charge" licence | no, loaded from the jsDelivr CDN at render time | https://gsap.com/licensing/ |
| Kokoro-82M (model) and `kokoro` (Python) | default narration voice, runs locally | Apache-2.0 | no, installed with `pip install "promptreel[kokoro]"` | https://huggingface.co/hexgrad/Kokoro-82M |
| misaki | Kokoro's text-to-phoneme step (installed with kokoro) | Apache-2.0 | no | https://github.com/hexgrad/misaki |
| espeak-ng (optional) | Kokoro's fallback for unusual words | GPL-3.0 | no, optional system package | https://github.com/espeak-ng/espeak-ng |
| Archivo Black (`assets/fonts/ArchivoBlack-Regular.ttf`) | caption font | SIL Open Font License 1.1 (`ArchivoBlack-OFL.txt`) | yes | https://github.com/Omnibus-Type/ArchivoBlack |
| League Gothic (`assets/fonts/LeagueGothic.ttf`) | title-stamp font | SIL Open Font License 1.1 (`LeagueGothic-OFL.txt`) | yes | https://github.com/theleagueof/league-gothic |
| Anthropic API / OpenAI-compatible endpoints / Claude Code | write the script and scene plan | the provider's terms | no | https://www.anthropic.com/legal |
| ElevenLabs (optional) | alternative voice with your own key; check your plan allows commercial use | ElevenLabs terms | no | https://elevenlabs.io/terms-of-use |

**Music and sound effects:** none are sampled. `promptreel/audio.py` generates them with code (sine pads, plucks, filtered noise), so there is nothing to license. Generated output is yours; we dedicate the generator's sound output to the public domain (CC0). If you set `audio.music` to your own file, make sure you may use it.

**Characters and sets** (`assets/lib/blocky.js`, `kit.js`, `reel.js`) are original procedural models written for this project, MIT.

**Demo video** (`docs/demo.mp4`, `docs/demo.gif`): made with this tool from a public-domain historical topic (the Pig War of 1859), Kokoro voice `am_michael`, script and plan written by Claude.

## When you post

Videos made with promptreel are AI-generated (script, voice and visuals). **Turn on the platform's "AI-generated" label** when you post (TikTok: "AI-generated content"; YouTube: "Altered or synthetic content"; Instagram: "AI info"). Check facts before you post; the LLM can be wrong.
