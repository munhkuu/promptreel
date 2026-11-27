# Publishing promptreel

Checked on 2026-11-28: `gh repo view munhkuu/promptreel` → "Could not resolve to a Repository", so the name is free.

**Description** (under 350 characters):

> Type a topic, get a finished 1080×1920 short: LLM script (Claude, Ollama or your own), validated scene plan, free local Kokoro voice, word-synced captions, an animated blocky 3D set (Three.js) and generated music, rendered with HyperFrames. Narration always stays intelligible.

**Topics:** ai-video, text-to-video, short-form-video, tiktok, youtube-shorts, hyperframes, threejs, tts, kokoro, python

```bash
cd ~/Projects/promptreel
gh auth login    # once; gh is at ~/.local/bin/gh
gh repo create munhkuu/promptreel --public --source . --remote origin --description "Type a topic, get a finished 1080×1920 short: LLM script (Claude, Ollama or your own), validated scene plan, free local Kokoro voice, word-synced captions, an animated blocky 3D set (Three.js) and generated music, rendered with HyperFrames. Narration always stays intelligible." --push
gh repo edit munhkuu/promptreel --add-topic ai-video,text-to-video,short-form-video,tiktok,youtube-shorts,hyperframes,threejs,tts,kokoro,python
git tag -a v0.1.0 -m "v0.1.0" && git push origin v0.1.0
gh release create v0.1.0 --title "v0.1.0" --notes-file CHANGELOG.md
```

After pushing, check the Actions tab: the `unit` job ran locally; the `e2e` job (a 5 s render on GitHub's runner) has only been run on this laptop.
