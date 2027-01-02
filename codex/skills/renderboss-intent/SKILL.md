---
name: renderboss-intent
description: Make the last page "from the intent to the scene" (the line of intent with its line drawing, the 3D before the finish, the finished scene and four checks) for the user's own architecture work. "AI로 완성, 설계는 그대로" (finished with AI, design unchanged) is set only when floors, windows and doors, materials and large furniture are recorded as the same and the user confirmed it. Not for client work, works kept as plain 3D renders, or picture generation or editing.
---

# RenderBoss - the last page, from the intent to the scene

`<plugin root>/scripts/intent_page.py` puts one line of intent and four cells (line drawing of the one moment, 3D before the finish, finished scene, checks) on a 1920×1080 PNG. Pictures are shown whole (never cut or stretched); no AI makes or edits anything and nothing is sent. Pillow is needed; do not install it yourself. The words on the page are Korean.

**The program does not recognize what a picture shows.** It only compares what is typed in the record. The record and its hashes are no proof that the user confirmed it or that the finished picture was made from this 3D.

## 1) Before opening any picture - the conditions of the brief
Read the brief table (02_Brief) first. Go on only when **all three** hold. Otherwise make no page; when a row is missing or unclear, ask instead of guessing.

| Row | Value to go on | Option |
|---|---|---|
| kind of work | the user's own work, `내 작품` (never client work, `고객 작업`) | `--work-kind own` |
| `마지막 한 장` | `넣기` | `--last-page 넣기` |
| `실사화` | `GPT(Codex)` or `AGY` (not `3D 렌더 그대로`) | `--finish ai` |

Also take `의도 한 줄` (up to 60 characters) and `한 순간 선 그림` (a PNG path relative to the work folder; make it absolute) from the table. `한 순간` is for reference only.

## 2) Get the record
```
python "<plugin root>/scripts/intent_page.py" record --work-kind own --last-page 넣기 --finish ai --model "<3D before the finish>" --after "<finished scene>"
```
Copy `record_skeleton` of the answer into a UTF-8 `.json` file in the work folder. `record` writes nothing.

## 3) Open both pictures yourself and fill it in
`intent` is the line of intent, exactly. For each item write **what is seen on the 3D (`model`) and on the finished scene (`finished`) separately**. Write only what is visible; leave a side you could not see as `null`.

| Item | What goes in `model` and `finished` |
|---|---|
| `floors` | a number |
| `openings` (windows and doors) | `{"windows": 4, "doors": 1}` - when **position or size** differs, `result` is `다름` even with equal counts |
| `materials` | `["red brick - ground floor wall"]` - name and where; the same words on both sides when the same |
| `furniture` (large) | `["long table 1 - before the living room window"]` - count and placement; the same words on both sides when the same |

- `result`: `일치` (same), `다름` (differs), `확인 못 함` (could not check), `해당 없음` (none). **`해당 없음`** only when the place is visible in both pictures and nothing is there (`[]` or 0; not for floors). What cannot be seen is `확인 못 함`.
- Hidden, or a different view so that it cannot be compared: `확인 못 함`. Fill `same_view` (is it the same view in both pictures) by looking.
- `note` is a short reason (it is in the answer only, not on the page).

## 4) Ask the user, then make
Check first (nothing is made).
```
python "<plugin root>/scripts/intent_page.py" make --record "<record.json>" --sketch "<line drawing.png>" --model "<3D>" --after "<finished scene>" --check
```
Show the user a table - item, seen on the 3D, seen on the finished scene, value (`checks` of the answer), whether the words are set (`badge`) and why not (`reasons`) - and **make the page only after a yes**. When the table, a picture or the record changes, ask again.
```
python "<plugin root>/scripts/intent_page.py" make --record "<record.json>" --sketch "<line drawing.png>" --model "<3D>" --after "<finished scene>" --out "<work folder>/<new name>.png"
```
- Each answer is one JSON line; only exit code 0 is success (2 = refused, 3 = no result). Otherwise report `cause` as it is and do not work around a condition.
- The words are set only when all four are the same (or none) and the view and the shape of the pictures agree. **Never change the record to get the words in.** With any `다름` or `확인 못 함` the page has no words, and the values show in its check cell.
- On `record_is_for_other_pictures`, run `record` again and ask again. On `output_exists`, use a new name.
- When a line does not fit (`text_too_wide`), ask; do not shorten it yourself. Only a font with the SIL OFL notice is used (`--font`; download none).
- Open the page and look at it. "설계는 그대로" only means the same as the 3D that was made: not that it can be built or meets the law.
