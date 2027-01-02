---
name: renderboss-intent
description: Make the last page "from the intent to the scene" (the line of intent with its line drawing, the 3D before the finish, the finished scene and four checks) for the user's own architecture work. "AI로 완성, 설계는 그대로" (finished with AI, design unchanged) is set only when floors, windows and doors, materials and large furniture are recorded as the same and the user confirmed it. Not for client work, works kept as plain 3D renders, or picture generation or editing.
---

# RenderBoss - the last page, from the intent to the scene

`<plugin root>/scripts/intent_page.py` puts one line of intent and four cells (line drawing of the one moment, 3D before the finish, finished scene, checks) on a 1920×1080 PNG. Pictures are shown whole (never cut or stretched); no AI makes or edits anything and nothing is sent. Pillow is needed; do not install it yourself. The words on the page are Korean.

**The program does not recognize what a picture shows.** It only compares what is typed in the record. The checked snapshot and record do not prove that the user confirmed it or that the finished picture was made from this 3D.

## 1) Before reading any file - permission and the brief
Check existing read permission and the work folder and files designated by the user before opening the brief. If permission or the file is unclear, ask before opening it. Read the permitted brief table (02_Brief) and go on only when **all three** hold. If a row is missing or unclear, ask.

| Row | Value to go on | Option |
|---|---|---|
| kind of work | the user's own work, `내 작품` (never client work, `고객 작업`) | `--work-kind own` |
| `마지막 한 장` | `넣기` | `--last-page 넣기` |
| `실사화` | `GPT(Codex)` or `AGY` (not `3D 렌더 그대로`) | `--finish ai` |

Also take `의도 한 줄` (up to 60 characters) and `한 순간 선 그림` (a PNG path relative to the work folder; make it absolute) from the table. `한 순간` is for reference only. Before reading an image or passing it to a command, check existing read permission, the designated file within the work folder and its role for each of the line drawing (when it is a PNG file), 3D and finished scene.

### The line drawing: only one of three
| What you got | Where it goes |
|---|---|
| a PNG file | `--sketch "<line drawing.png>"` |
| line coordinates as chat text | `lines` and `lines_note` of the record. Leave out `--sketch` |
| nothing | leave out `--sketch`, `lines` stays `null`. That cell holds the intent line alone |

- `lines` is `[[x1,y1,x2,y2],...]`, 1 to 200 of them, on an 800×500 canvas with the origin at the top left (x 0 to 800, y 0 to 500). Copy the values as they were given. Never make coordinates up; when one is outside the canvas or there are more than 200, ask instead of changing or dropping any. The program draws the lines into the cell itself; make no PNG for them.
- `lines_note` is the one line shown under the drawing (up to 60 characters) and always goes with `lines`. Ask when none was given.
- A PNG and `lines` together are refused (`sketch_and_lines_both`). JPG is not taken.

## 2) Get the record
```
python "<plugin root>/scripts/intent_page.py" record --work-kind own --last-page 넣기 --finish ai --model "<3D before the finish>" --after "<finished scene>"
```
Copy `record_skeleton` of the answer into a UTF-8 `.json` file in the work folder. `record` writes nothing.

## 3) Open both pictures yourself and fill it in
`intent` is the exact line of intent. Never put the conclusion in the title or a reason. For each item write **what is seen on the 3D (`model`) and on the finished scene (`finished`) separately**. Set `model_visible` or `finished_visible` to `true` only when the relevant area was visible on that side. Leave hidden or unobserved areas marked `false` and use `null` for a side with no observations.

| Item | What goes in `model` and `finished` |
|---|---|
| `floors` | a number |
| `openings` (windows and doors) | `{"windows":1,"doors":0,"window_details":[{"position":"west wall","size":"140x160"}],"door_details":[]}`. Record a position and size for every observed window and door. Leave out details that could not be seen. |
| `materials` | `[{"name":"red brick","location":"ground floor wall"}]`. Record the name and location separately. |
| `furniture` (large) | `[{"name":"long table","count":1,"placement":"by the living room window"}]`. Record the count for each type and placement. |

- `result`: `일치` (same), `다름` (differs), `확인 못 함` (could not check), `해당 없음` (none). Use **`해당 없음`** only when both sides are visible and empty (`[]` or zero windows and doors with empty detail lists, never for floors). A hidden area is unverified even if both counts are zero. Missing fields such as the position or size leave a visible item unverified.
- Hidden, or a different view so that it cannot be compared: `확인 못 함`. Fill `same_view` (is it the same view in both pictures) by looking.
- Leave `note` empty for `일치` or `해당 없음`. Short reasons for `다름` or `확인 못 함` appear in the PNG with the view and ratio judgments. A reason that does not fit on one line is refused before saving.

## 4) Ask the user, then make
Check first (nothing is made).
```
python "<plugin root>/scripts/intent_page.py" make --brief "<02_Brief.md>" --record "<record.json>" --sketch "<line drawing.png>" --model "<3D>" --after "<finished scene>" --check
```
Put `--sketch` in the two commands only when a PNG file was given. Show the images by role, where the line drawing comes from (`sketch_source`: `png`, `lines` with the count and the note, or `none`), intent, view and ratio, the full table (`checks`), whether the words are set (`badge`), and any reasons (`reasons`) from this check. **Keep the `checked_snapshot` value from the check the user confirmed.** If handing off, pass that exact value, the same brief, record, picture paths and font choice, and the new output path. The receiving agent checks existing read permission and the files first. If the brief, table, role-specific image or another input changes, or the command returns `checked_snapshot_changed`, repeat the process starting with permission and the brief. Never substitute a new check value without user confirmation.
```
python "<plugin root>/scripts/intent_page.py" make --brief "<02_Brief.md>" --record "<record.json>" --sketch "<line drawing.png>" --model "<3D>" --after "<finished scene>" --checked-snapshot "<confirmed value>" --out "<work folder>/<new name>.png"
```
- Each answer is one JSON line; only exit code 0 is success (2 = refused, 3 = no result). Otherwise report `cause` as it is and do not work around a condition.
- The words are set only when all four are the same (or none) and the view and the shape of the pictures agree. **Never change the record to get the words in.** With any `다름` or `확인 못 함` the page has no words, and the values show in its check cell.
- On `record_is_for_other_pictures`, run `record` again and ask again. On `output_exists`, use a new name.
- When a line does not fit (`text_too_wide`), ask; do not shorten it yourself. Only a font with the SIL OFL notice is used (`--font`; download none).
- Open the page and look at it. "설계는 그대로" only means the same as the 3D that was made: not that it can be built or meets the law.
