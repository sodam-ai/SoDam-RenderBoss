---
name: renderboss-thumbnail
description: Make two draft thumbnails or covers (a and b) per place for an architecture or interior work - YouTube, Instagram, LinkedIn, Behance, a personal portfolio site, Litly - from the finished picture, 3D model, drawing and before picture the user has, with the words the user wrote. Pictures are never cut or stretched and the words are used exactly as given. Not for picture generation or editing, not for posting or uploading, not for thumbnails unrelated to architecture.
---

# RenderBoss - thumbnail drafts for an architectural work

`<plugin root>/scripts/thumb_make.py` places the user's pictures **whole** (never cut, never stretched, never under words) on a plain background, sets the user's words, and makes drafts a and b for each chosen place. It makes and edits no picture with an AI, and it posts, uploads and sends nothing.

- Use it only when the user asks for a thumbnail or a cover.
- Ask where it is going and make only those places: `youtube` 1280×720, `instagram` 1920×1080, `linkedin` 1200×627, `behance` 1616×1264, `portfolio` (personal site) 1600×900, `litly` 1080×1080.
- Each answer is one JSON line. Only exit code 0 means success (2 = refused, 3 = no result). Otherwise report `cause` and the values that come with it as they are: add no cause of your own and do not work around a condition.
- All paths are absolute and the sources are only read. Pillow is needed. If it is missing, say so and do not install it yourself.

## Words
- Use the words **exactly as the user gave them**. Do not make up, polish or shorten them, and do not break lines yourself.
- Only **what was really done** is written. Do not suggest clickbait, or words that read as a real commission or a finished building. For a remodeling work suggest "리모델링 콘셉트" (remodeling concept) rather than "가상" (virtual): on `says_virtual`, say so and let the user decide. Signs that look like a play button are refused.
- The words are given in a UTF-8 `.json` file (`--words-file`). Only `title` (1 or 2 lines) is needed. `line` (one short description), `labels` (names under the `plan`, `model`, `after`, `before` pictures; only those given are drawn) and `places` (other words for one place) are optional. The Litly title is one line.

```json
{"title": ["First title line"], "line": "One short description", "labels": {"before": "before"},
 "places": {"litly": {"title": "Short title"}}}
```

- Only a font whose terms of use in the file are the standard notice of the SIL Open Font License 1.1 and nothing else is used. An added sentence or another record of terms refuses it (`font_terms_not_confirmed`), even an OFL font. Noto Sans KR of Windows is looked for; without it the tool stops with `font_not_found` (`--font "<font file>"`). Do not download a font; none is shipped. Pass on `font` of the answer (file, copyright line, terms) and say it was not compared with the publisher's own text.

## Pictures
- Use only real result pictures of this work. One of `--after` (finished picture), `--model` (3D), `--plan` (drawing) is needed. `--before` and `--detail` (small inside pictures, up to 2, YouTube only) are given only when they exist.
- `--before` must show **the same view**. The tool only compares the shape (`views_differ_in_shape`). Open both pictures and tell the user whether the view is the same (`same_view_not_checked`). When it is not, suggest leaving out `--before`.
- The tool does not change the colors of a picture. For an evening cover the user needs an evening picture of their own.
- A small picture is enlarged 1.25 times at most (on `picture_too_small`, tell `least_size`).

## Commands
Check first (nothing is made; `--out-dir` and `--name` are not needed).
```
python "<plugin root>/scripts/thumb_make.py" --words-file "<words.json>" --for youtube litly --after "<finished picture>" --before "<picture before>" --check
```
When `ready` is true, make them.
```
python "<plugin root>/scripts/thumb_make.py" --words-file "<words.json>" --for youtube litly --after "<finished picture>" --before "<picture before>" --out-dir "<existing folder>" --name "<work name>"
```
- The files are `<name>-<place>-<a|b>.png`. When any of these names is taken, nothing is made.
- `--format`: `png` (default) or `jpg`. `--tone`: `dark` or `light` (without it only LinkedIn is light). `--accent "#RRGGBB"`: color of the accent bar (without it, taken from the finished picture). Let each work have its own colors, layout and words.
- What `--check` refuses is refused when making. On `text_too_wide`, `one_title_line_only` or `letters_missing_in_font`, do not change the words yourself: ask how to change them (`places` holds other words for one place).
- When one place cannot be done, no file at all is made. When writing stops midway, report `files_written` and `leftover_work_folder` as they are.

## Showing the drafts
- **Open** a and b of each place and look (words inside, picture size, before and after showing the same view). Report `not_used`, `labels_not_drawn` and `line_not_drawn` (Instagram, Behance and Litly have no description line).
- The user looks and chooses before anything is final. Do not choose for them, and post or send nothing.
- Upload size limits of the places were not checked. Report `bytes`.
