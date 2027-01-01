# Family Memoir

[中文](README.md) · [Watch the fictional nine-second demo](share/院灯_v1.mp4)

Turn an interview into a family film with traceable sources, a chapter player and a record of what the family actually approved. Built with Codex assistance. Prompts, sample data, diagnostics and the review player are primarily in Chinese.

![Three frames from the generated courtyard story](share/preview.jpg)

## Try it without private material

Ask an assistant with access to the repository to read `family-memoir/SKILL.md` and conduct a fictional interview about a factory bell. Ask it to skip a topic, pause and resume. For installation see [Codex Skills](https://learn.chatgpt.com/docs/build-skills). Copy the skill folder to `.agents/skills/` in the target project without overwriting a previous installation.

From the repository root, use Python 3.10+ and its standard library.

~~~sh
python -B -X utf8 family-memoir/scripts/memoir_trace.py family-memoir/assets/example.json --find F02
python -B -X utf8 -m unittest discover -s . -p "test_*.py"
~~~

The lookup returns shots S02 and S03. Only explicitly registered links are checked. For a silent film with Chinese captions, install FFmpeg with libx264, AAC, PNG, subtitles and scale reset_sar support, ffprobe, and a Chinese font. Pick a new output directory.

~~~sh
python -B -X utf8 family-memoir/scripts/demo.py --check
python -B -X utf8 family-memoir/scripts/demo.py ../memoir-demo
~~~

Open the HTML file in the output project's 05_成片剪辑 folder alongside its MP4. The scripts do not run an AI model. Semantic review requires a separate assistant and human confirmation. No voice cloning or image generation service is bundled.

Keep real footage, notes and source manifests outside the repository. Only use fictional examples in issues. Confirm consent before sharing information with a hosted assistant.

## License

[MIT](LICENSE). Keep the copyright and permission notices with copies or substantial portions. This license does not grant rights to private family materials.

## Continuity and screening

Project notes track decisions, visual references and lessons. An independent reviewer can help with complex edits when authorized. With FFmpeg and ffprobe installed, run the read-only check on the intentionally silent demo:

~~~sh
python -X utf8 family-memoir/scripts/review.py "share/院灯_v1.mp4"
~~~

Review cues flag black frames, silence, still shots and fast sidecar subtitles. They never approve or change the film.
