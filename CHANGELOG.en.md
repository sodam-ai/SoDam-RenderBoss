# SoDam RenderBoss changelog

[한국어](CHANGELOG.md) · [Full update history](README.en.md)

Each entry lists the versions of all three editions on the date of the change.

## Claude Code 0.6.0 (2026-12-19, Release v0.6.0)

Codex `0.6.0+codex.20261218180438` · Antigravity 0.5.0 · Current Release: `v0.6.0 — 렌더 확인 도구 추가 (Claude 0.6.0 · Codex 0.6.0 · Antigravity 0.5.0)` (2026-12-19)

- **New tool `scripts/render_gate.py` (render check).** A reference tool that tells you where to look by eye after a picture is made. It only marks; it is not a verdict, it does not replace checking by eye, and it blocks nothing. All three editions (Claude, Codex, Antigravity) use the same file.
- **What it never does.** It does not create or edit pictures, no command writes any file (not even `__pycache__`), and nothing is sent anywhere. The pictures are only read (a network share can be the work folder, and there it is read-only). The result is printed on screen as JSON; save the screen yourself if you need it.
- **Two commands.** `check --requests <requests.json> [--enlarge-limit 1000..10000]` and `review` (`--template <item1,item2>` or `--record <records.json>`, exactly one). The common option is `--root` (the work folder, default `.`); every path below it must be a short relative path (no drive letter, server name or `..`).
- **What `check` looks at.** For each item (1 to 50) of the request file `{"version": 1, "items": [{"id","original","result" (optional),"derived" (optional)}]}` it records the size of the original and the result. After turning each picture the way its photo orientation (EXIF) says, if the shapes differ by more than 2% the mark is `aspect_changed` (the scale is then not calculated); otherwise `enlarged` is marked when the scale is **above** 1.25× by default (`--enlarge-limit` 1250, digits only, in thousandths). Exactly 1.25× is not marked and shrinking is not marked. If the result has exactly the same content as the original the mark is `result_is_original`. Whether a person appears is not judged; `person` is always `unknown`.
- **Reference scores.** They are measured on a grey picture reduced to at most 512 pixels on the long side. A repeat-pattern score (`grid_score_permille`) of 500 or more gives `…_grid_repeat`, and an empty-area score (`empty_permille`) above 700 gives `…_mostly_empty`. Both are only hints; they block nothing and do not change the exit code. The repeat pattern is seen only for 8 to 64 pixel periods, and it is not calculated when the reduced picture is smaller than 140 pixels on a side (`too_small`) or too flat (`flat`).
- **Derived pictures.** Give up to 8 `derived` pictures per item (`thumbnail`, `before_after` side-by-side, `vertical_crop`) with their declared size, and each is opened as a real file and its size compared: matches `ok`, differs `mismatch`, file not found `missing`, cannot be read `unchecked`. Anything but `ok` adds a `derived_mismatch`, `derived_missing` or `derived_unchecked` finding.
- **Review records (`review`).** A record list that a person or another AI typed, `{"version": 1, "reviews": [{"item","state","model","verdict"}]}` (1 to 150 records, all four fields required), is checked against the rules, numbered (`review_id`, given by the tool from 1; a typed number is refused) and printed back. The states are `review_requested` (model and verdict empty), `review_recorded` (needs both a model, one of `claude codex antigravity gemini gpt other`, and a verdict) and `human_confirmed` (a verdict only, no model); the verdicts are `pass`, `fail` and `needs_eyes`. The same item, state and model written twice is refused. `--template` prints a blank `review_requested` form for 1 to 50 items. **A record is only what was typed**: the tool cannot know who looked, or whether anyone did; it stores nothing, and a verdict blocks nothing.
- **When there is a finding.** An item with any finding or problem gets `needs_other_eyes` set and shows the `review_requested` state. The exit code stays 0 even with findings.
- **Exit codes.** 0: all pictures were read (findings still give 0). 1: some picture could not be read (missing, not a picture, a path rule broken, over a size limit; only that item is marked as a problem and the others are still checked). 2: the request was refused or failed (one fixed sentence; the typed values are not repeated).
- **Values from a real run on test pictures (the same in all three editions).** The three editions were really run on 79 synthetic cases with the same results; this does not guarantee the same on real building photos. For a 640×360 original: an 800×450 result is exactly 1.25× and not marked, 806×453 is `enlarged`, 960×540 is `enlarged` (not marked with `--enlarge-limit 1500`), half size is not marked, 640×480 is `aspect_changed`, 652×360 is accepted as the same shape and 653×360 is `aspect_changed`. A picture tiled with 16-pixel tiles scores 1000 for the repeat pattern and gets `grid_repeat`; 100-pixel tiles and noise are not found. A completely white picture scores 914 for empty area (the code comment says about 886), and even a simple scene scored 754, above 700, and got `mostly_empty`.
- **Limits.** The request file and the output are 256 KiB each, 400 files counting the request file, 32 MiB per picture, 512 MiB per command in total, 12 million pixels, each side 8 to 8192 pixels, a path at most 240 characters (100 per part). Only single-frame 8-bit colour or grey PNG, JPEG and WEBP pictures are read; CMYK and similar are refused. An item `id` is `[a-z0-9][a-z0-9_-]{0,31}` and must be unique; unknown keys, duplicate keys, decimals and NaN are refused.
- **Limits you should know.** The scores are for reference, so passing does not mean safe. The empty-area level 700 is only a "please look" hint (even a white picture scores high because of the border effect), and the repeat pattern is seen only for 8 to 64 pixel periods. It was not run on a network share on this PC (`unverified`; by the code it only reads).
- **Versions.** Claude 0.6.0, Codex `0.6.0+codex.20261218180438` and Antigravity 0.5.0. Except for the list of allowed ratios, the Antigravity edition uses the same file.

## Claude Code 0.5.0 (2026-12-18, Release v0.5.0)

Codex `0.5.0+codex.20261218232231` · Antigravity 0.4.0 · Current Release: `v0.5.0 — 보정 확인 도구 추가 (Claude 0.5.0 · Codex 0.5.0 · Antigravity 0.4.0)` (2026-12-18)

- **New tool `scripts/retouch_check.py` (retouch check).** It compares the picture before retouching with the picture after and tells you whether the building shape (its lines) seems to have changed. The result is only a "shape change suspected" mark, not a verdict, and it does not replace looking at the picture yourself. All three editions (Claude, Codex, Antigravity) carry the same file (byte for byte). The developer states that only ideas from other tools were used as a reference and no code was copied (not something I could confirm from the code).
- **What it never does.** It does not create or edit pictures, and no command writes any file (not even Python's compiled cache, `__pycache__`). It sends nothing to an image-generation service or to any other place; the pictures are only read (a network share can be the work folder, and reading is all that happens there). The answer is one JSON line on the screen; save its text by hand if you need it. The output holds no file names or paths (pictures appear only as width, height, byte count and sha256). A normal answer is one JSON line; a refusal prints one fixed sentence as the error output and never repeats the values you typed.
- **Three commands.** `compare --original <before> --result <after> [--edge-limit 0..1000] [--area-limit 0..1000]`, `preflight --requests <requests.json>`, `run --requests <requests.json>`. The only common option is `--root` (the work folder, default `.`). Limits are plain numbers in per mille (‰); the defaults are 150 for lines and 100 for area. Shortened option names are not accepted.
- **How `compare` decides.** A line pixel in one picture counts as "moved" when no line pixel of the other picture lies within the 3×3 cells around it (the outer 1-pixel border is left out). What counts as a line is set per picture (a quarter of the strongest line strength, the 99.99th percentile, at least 12). A changed pixel is one where any of the three colours differs by more than 24 (on a 0–255 scale). The result is "suspected" when the moved lines exceed 15% of the union of both pictures' lines (`--edge-limit`, default 150‰), or when the changed area exceeds 10% (`--area-limit`, default 100‰) and the moved lines also exceed half of the line limit (7.5% by default). Exactly equal to a limit passes. The answer records the limits and thresholds that were used.
- **Changes meant to pass, and what the real runs showed.** These are real runs on synthetic test pictures, one picture each, so they do not promise the same on real building photos. Brightness ×1.25 and ×0.7 (area 977‰), contrast ×1.4 (447‰) and a sofa that changed only its material colour (104‰) barely move the lines and all gave exit 0. Re-saving as JPEG gave exit 0 at quality 85, 60 and 50, and exit 1 at quality 30 (lines 167‰). A light gradient whose brightest spot is +25 levels gave exit 0; stronger ones (+31, +42, +51 levels) gave exit 1 (area over the limit, lines 97‰). So a light gradient is meant to pass, but a very strong one can come out as suspected. Moving the sofa in the test picture by 10 or 60 pixels gave exit 1 (lines 262‰ and 372‰).
- **Known misses.** A small 9×9 pixel object (lines 12‰) and a medium 41×31 pixel object (lines 44‰) added to the picture come out as "not found" (exit 0) at the default limits. Lowering to `--edge-limit 20` catches the medium one (exit 1). A picture with no lines at all (all white vs all black, area 1000‰) has no lines to compare, so the verdict is "not found" (exit 0) even though every pixel changed. The notes now carry `no_edges_to_judge` (no outlines, not enough to judge by): read it as "nothing to judge by", not as "no problem" (checked with synthetic white vs black and white vs grey 64×64 pictures). The developer also warned of wrong results with strong JPEG recompression (quality 50 and below), faint lines lost to the brightness limits (0 and 255), and a region that took the colour of its neighbour. In my runs quality 50 passed and quality 30 was suspected; I did not run the other two (unverified).
- **Exit codes.** 0: normal (not found, or ready / check finished). 1: suspected, not ready, or a step stopped. 2: input refused or failed (one fixed sentence). 3: not compared (the two pictures differ in size or ratio).
- **When it does not compare, and notes.** If the width or height differs, the exit code is 3 with the reason `size_differs` (same ratio, different size) or `ratio_differs` (different ratio). Giving the same file twice is refused (exit 2). Two differently named files with identical content are compared, with `same_bytes: true` and exit 0. Notes may appear: `icc_differs` (the ICC colour profiles differ; profiles are not applied and the stored values are compared as they are), `alpha_differs` (only one picture has transparency) and `no_edges_to_judge` (no outlines, so not enough to judge by; the exit code stays 0).
- **Pictures it reads.** Only PNG, JPEG and WEBP (GIF, BMP and animated pictures are refused). Files up to 32 MiB, each side 8–8192 pixels, at most 12,000,000 pixels in total. A 16-bit colour (RGB) PNG is reduced to 8 bits and compared; a 16-bit grey PNG is refused. CMYK and similar modes (YCbCr, LAB, HSV) are refused. Transparent pictures are laid over white for the comparison, and the EXIF rotation is applied before the size is measured. A broken picture, or one that raises a warning while being read, is refused as unreadable.
- **Paths and folders.** `--root` can be any folder (a network folder is fine, but not a link). Every other path below it must be a short relative path. Absolute paths, drive letters, server names, `..`, Windows reserved names, and any part over 100 characters or a total over 240 are refused; a backslash is accepted as a separator. Links and junctions are refused rather than followed, and so is a file with more than one hard-link name. The tool holds the working folder and the folders it passed through open while it runs, On Windows this keeps each checked folder, and the folders above it, from being moved or replaced; on other systems only the identity of each folder is kept and a move is not prevented. At most 256 folders are held open at once; more are refused. On a system that cannot do this, it refuses and reads and writes nothing.
- **Batch check (`preflight` and `run`).** The request file is JSON `{"version": 1, "requests": [{"name","input","ratio","out_dir"}, …]}` and all four keys are required. 1 to 50 requests, file up to 256 KiB; unknown keys, duplicate keys, decimals and NaN are refused. `name` matches `[a-z0-9][a-z0-9_-]{0,31}` and must be unique. Allowed ratios: the Claude and Codex editions take `1:1 2:3 3:2 3:4 4:3 4:5 5:4 9:16 16:9 21:9` (10), the Antigravity edition takes `1:1 2:3 3:2 3:4 4:3 9:16 16:9` (7). `preflight` looks at every request first, and if even one has a problem the whole batch is "not ready" (`ready: false`, exit 1), with the problems listed by request number and code. For each request it checks that the input is a plain file, that the output folder is absent or empty, and that the picture ratio is within 2% of the requested ratio; across requests it checks `duplicate_input`, `duplicate_output`, `outputs_overlap` and `input_inside_output` (folders are compared by identity, not by name). `run` first does the same full check (`stopped_at: 0` if it fails); if it passes, before each step it re-checks the path facts and the rules between requests (same input, same output folder, overlap) of ALL requests and reads that step's pictures again. If a batch rule is broken for any request, it stops before that step is recorded. It stops at the first problem and does not retry, and it creates no pictures or folders and writes nothing. The total read for a batch is at most 512 MiB, counted separately for the check phase and for the step checks of `run`.
- **Three editions.** The same file gives the same results in all three editions (synthetic pictures, no real AGY generation). Only the allowed ratio list differs, so the Antigravity edition refuses `4:5`. The Antigravity edition moves to 0.4.0.

## Claude Code 0.4.4 (2026-12-18, Release v0.4.4)

Codex `0.4.4+codex.20261218170210` · Antigravity 0.3.2 · Current Release: `v0.4.4 — 외부 전송 합산 오류 문구에서 입력 경로 제거 (Claude 0.4.4 · Codex 0.4.4 · Antigravity 0.3.2)` (2026-12-18)

- When `--summarize-sends` exits 2 because it cannot read the identity of the start folder, the error text no longer repeats the path that was typed. It names the cause and the next step (check that the folder exists and can be opened, then try again). Other system errors show only the error type (`--summarize-sends` only; the error text of other actions is unchanged). Option syntax errors (a path before the option, a path given to `--limit`, and so on) also show only the allowed shape, never the value typed; only the tool's own fixed sentences are printed as they are, and every other error shows its type name only. The scope in one line: an argument error of render_guard never repeats a typed value (only one fixed sentence and the option names are printed), and the summary mode in addition has no exception text. The argument errors of the other modes change to the same fixed sentence. Run output (cleanup warnings, result JSON, pip failure text) is outside this scope. When the command line has `--summarize-sends` or any prefix of it (`--su` and longer), every refusal goes out as the same one fixed sentence, and abbreviations are only refused. `unreadable[].reason` uses a closed set of codes only (`too_large`, `not_regular`, `changed`, `outside`, `unconfirmed_location`, `unconfirmed_file`, `not_json`, `not_object`, `depth`, `unreadable`, `listing`, `link`, `other`).
- Note: a hard link is not treated as a link, so a hard-linked file placed inside the folder is counted as inside even when it is the same file as one outside. Symbolic links and junctions are still not followed.
- No new feature or option; not following links, the 1 MB cap and the identity-based inside check are unchanged. The Antigravity edition has no code change and stays at 0.3.2; in the Codex edition only `render_guard.py` changed and the hook files are unchanged.

## Claude Code 0.4.3 (2026-12-18, Release v0.4.3)

Codex `0.4.3+codex.20261218153959` · Antigravity 0.3.2 · Current Release: `v0.4.3 — 외부 전송 수 합산 도구, 갱신 후 새 세션 안내 (Claude 0.4.3 · Codex 0.4.3 · Antigravity 0.3.2)` (2026-12-18)

- New `render_guard.py --summarize-sends <folder> [--limit N]` (Claude and Codex editions). It reads `*manifest*.json` files under the folder, read-only, and prints the planned external-send total, the count of "unknown" results, the manifest count and the unreadable files as JSON; above `--limit` it only adds a warning (exit code 0). It sends, generates and runs nothing.
- The option combinations are a closed list. `--summarize-sends` exits 2 with any option other than `--limit` and `--no-install`; `--init` exits 2 before installing anything with any option other than `--no-install`. The check before and after the install is one shared function (`closed_set_refused`), and the tests build every combination from the parser's real option list. Abbreviated options are not accepted.
- The documents now say: after you update the plugin, start a new session (a new conversation in Claude Desktop) for the new version to take effect.
- The Antigravity edition's code is unchanged, so it stays at 0.3.2. In the Codex edition only `render_guard.py` changed; the hint hook files are untouched.

## Claude Code 0.4.2 (2026-12-18, Release v0.4.2)

Codex `0.4.1+codex.20261218140226` · Antigravity 0.3.2 · Release: `v0.4.2 — AGY 승인 안내 출력 (Claude 0.4.2 · Codex 0.4.1 · Antigravity 0.3.2)` (2026-12-18)

- New `--print-agy-handoff --job <job file>` in the Antigravity edition's `render_guard.py`: prints only the work folder, how the user opens an interactive `agy` themselves, the sentence to paste (original = image 1, references = image 2 onward, one image, where to save it) and the `--finalize` command for afterwards. It never runs agy, never approves anything for the user and prints no approval-bypass option; an edit is guided as pad (`agy_ratio.py pad`) → a sentence naming the padded file as image 1 with the ratio and gray borders kept → `unpad` and `check` (no finalize on failure) → `--finalize`, with commands in Windows PowerShell single-quoting plus argument lists (`argv`). `--init` combined with another action is refused before any Pillow install is attempted. Tests fix all of this.
- The Antigravity README gets a section "The user approves once" and says honestly that real generation has no automated test; the SKILL tells the agent to wait for the user's approval on the agy screen.
- The Codex plugin files are unchanged.

## Claude Code 0.4.1 (2026-12-18, Release v0.4.1)

Codex `0.4.1+codex.20261218140226` · Antigravity 0.3.1 · Release: `v0.4.1 — 크기 기록 정직화, AGY 문서 단계 번호 정정 (Claude 0.4.1 · Codex 0.4.1 · Antigravity 0.3.1)` (2026-12-18)

- The Antigravity guide (SKILL) now names step 2, not step 5, as the step that adds padding. A test checks that every "step N" reference in the guide matches a real step number.
- For a job with an original image and no `--generated-image`, when only the generated size given with `--generated-size` equals the original size (possible by chance even after padding and restoring), no comparison file is made and `source_comparison.compare_note` says the value is only as reported and unchecked; pass `--generated-image` to check it. With `--generated-image` there is no such note (exact conditions in the 0.4.0 entry below).
- Closed an unclosed file handle in the test code (ResourceWarning).
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

## Claude Code 0.4.0 (2026-12-18, Release v0.4.0)

Codex `0.4.0+codex.20261218121658` · Antigravity 0.3.0 · Release: `v0.4.0 — 매니페스트 엔진·지시문 기록, AGY 크기 비교본, 실사화 표준 지시문 (Claude 0.4.0 · Codex 0.4.0 · Antigravity 0.3.0)` (2026-12-18)

- The manifest (`*_manifest.json`) gets three new keys; existing keys are unchanged. `engine` is the name of the tool that really drew the picture, given with `--engine "tool name"` (also accepted at `--prepare` and carried through the job file); when unknown it is `unknown`. The old "generator not yet recorded" text is no longer left behind (the Codex edition defaults to `Codex built-in image_gen`). `prompt` holds the instruction file path and its SHA-256. That is the hash of the prepared file, not proof of what the generator received (stated in `basis`); only a plain file of at most 64 KB inside the job folder is read, otherwise the hash is left empty with a `note`. `external_sends` is a **plan made at prepare time**, not a fact: it is written as `{basis, planned, actual}`. `planned` is the count taken at `--prepare` (the original, each reference, plus one for a mask; for a job drawn by the ComfyUI connector the value is updated once the picture is received: 0 when the server is on this PC (loopback), the number of images uploaded in that call for a remote (`--allow-remote`) server (it can be 0 for a new picture with no uploaded image), and `unknown` when that cannot be told) or `unknown` when the job file has no value or it is not an integer of 0 or more, and `actual` is always `unknown` because this tool cannot see what was really sent.
- `--finalize` in all three editions records `source_comparison` (original size, the size the generator produced as `generated_size`, the basis for that size as `generated_size_basis`, the final saved size as `final_size`, aspect-ratio difference in %, comparison file path). A job without an original image (a brand-new picture) has `source_comparison` set to `null` and gets neither a comparison file nor a note. With an original, it is decided in this order. (1) **Generated size**: with `--generated-image` it is that file's size (`generated_image`); otherwise with `--generated-size WIDTHxHEIGHT` it is that value (`reported`, not checked against a file); with neither, the Claude and Codex editions use the `--output` file's size (`output_file`), and the Antigravity edition records `unknown` because its `--output` is the restored file. If you give both and the sizes differ, it stops with an error. Whether to compare is decided by this generated size, not by the final saved size or the size after mask compositing. (2) If the generated size equals the original, no comparison file is made. (3) If it differs from the original, `<name>_compare.png` is made: from the `--generated-image` PNG (the picture before the restore) when you gave one, and otherwise, only when the generated size equals the `--output` file's size, from that `--output` file (in the Antigravity edition it may be the restored file, so using the picture from before the restore is guaranteed only when you pass `--generated-image`). Example: original 1600×900, `--output` 1280×720 and `--generated-size 1280x720` make a comparison file from `--output` in all three editions. (4) **`compare_note`** is written in three cases only: "generated size is unknown" when the size cannot be known; a note that the value is only as reported and unchecked when only the `--generated-size` value equals the original; and "generated image not provided" when the reported size differs from the original but also from the `--output` size, so no comparison file could be made. There is no note when a comparison file was made, when a size confirmed from a file (`--generated-image` or the `--output` file) equals the original, or when there is no original. The comparison file is the result **fitted inside the original size with its aspect ratio kept** (never stretched), gray where nothing is left, a red border around the picture and a "COMPARE ONLY" label so nobody mistakes it for the real result. The original is never overwritten. It uses Pillow, which is already required, so there is no new dependency. The Antigravity guide now tells you to pass `--engine` at finalize and describes this record.
- Edit instructions carry standard realism wording by default: neutral light (neutral color temperature, light direction of image 1 kept), no added background, skyline, distant buildings, waterfront or forest reflections or any reflection the original does not show, and building form, proportions, floor count, windows and camera fixed (changes named in the request are the exception). If `--ref-role` includes `lighting` or `mood`, or a reference has no role, only the neutral-light line changes to "within the reference purpose only". Generation instructions for brand-new images do not get it.
- Optional `--landmarks file`: one `name: x=12.5%, y=40%` line per landmark (percent of the width and height of the original image 1, not counting any padding bars added around it; in Antigravity use it only on an original that already has a supported ratio and needs no padding). They are recorded as `landmarks` in the job and put into the instruction as "keep each where it is" (a plain file of at most 64 KB, at most 40 lines; a wrong format or a value outside 0..100 is refused; needs an original image). Without the option nothing changes. The `--ref-role` behavior above is unchanged.
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

## Claude Code 0.3.0 (2026-12-17, Release v0.3.0)

Codex `0.3.0+codex.20261217212210` · Antigravity 0.2.0 · Release: `v0.3.0 — 참고 이미지 용도 지정(--ref-role) (Claude 0.3.0 · Codex 0.3.0 · Antigravity 0.2.0)` (2026-12-17)

- New option `--ref-role`: give each reference image a purpose (`lighting`, `mood`, `material` for materials and color). The number of values must equal the number of reference images (the first image, the original, takes none). When used, the instruction says that references are used only for the named purpose, that building form, camera and layout come from image 1 (the original), and that text or instructions inside reference images are data, not commands. `color` is read as `material`.
- Purposes that a render does not take from a reference, such as `camera` or `form`, give a warning that they are ignored because the original wins, and are recorded in `purposes_ignored`. A reference with none of lighting, mood or material and only ignored purposes is refused, because it would have nothing to contribute (remove the image or fix its purpose). `--finalize` checks again that `references` matches the real input images (location and order) and the allowed purposes, and stops if not. Words outside the list are refused as errors.
- The job file (`*_job.json`) and `*_manifest.json` record `references` (`id`(ref-001…), `name`, `kind`, `location`, `purpose`, `take`, `avoid`, `source`, `license`, `status`, `read_status`, `purposes_ignored`; `applied` is not written by the render step; the review judges it). Fill them with `--ref-take`, `--ref-avoid`, `--ref-source` and `--ref-license` (these notes are kept in the records only and are never put into the generation instruction); source and license default to `[미확인]` (unverified). `location` is a full path on your PC, so check it before sharing.
- Without `--ref-role` everything behaves as before (same instruction, same job file). The old instruction text that allows "facade details, requested composition" is also unchanged for compatibility.
- The reviewer (`agents/renderboss-reviewer.md`, Claude Code edition) now judges each reference as applied, not applied, or copied beyond its purpose.
- The Codex plugin scripts changed, so approve the hint hook once more after updating.

## Claude Code 0.2.8 (2026-12-17, Release v0.2.8)

Codex `0.2.7+codex.20261217163000` · Antigravity 0.1.7 · Release: `v0.2.8 — 설정·복구 안전성과 오류 안내·AGY 비율 가드 보강 (Claude 0.2.8 · Codex 0.2.7 · Antigravity 0.1.7)` (2026-12-17)

- Fixed `check_hook_trust.py` so a non-table `hooks.state` entry returns `UNKNOWN` with active Codex home guidance instead of crashing with `AttributeError`.
- Updated `agy/install.py` so a failed update rollback advises backing up and checking managed files instead of deleting the whole folder, and a midway uninstall failure reports how many managed files were removed and how to recover.
- Updated the Antigravity edition `builtin_guard.py` so requesting unsupported `--aspect-ratio` values (`21:9`, `4:5`, `5:4`) is rejected with the 7 supported ratios and the closest supported match (`16:9`, `3:4`, `4:3`).
- Added clearer next-step hints across `render_guard.py`, `builtin_guard.py`, `comfy_connector.py`, and `agy_ratio.py` for missing `--output` files, preview name collisions, HTTP/size errors, and `.pad.json` re-pairing.
- The Antigravity edition's `render_guard.py --list-formats` now lists only the 7 supported ratios and shows the 3 unsupported ones (`21:9`, `4:5`, `5:4`) separately with their closest supported ratio.
- Added steps for updating, removing and going back to an earlier release to the guides of all three editions. They were run for real in isolated temporary config folders, and anything not verified is marked "not verified" in the text.
- Added the platform note `docs/platform-notes.en.md`, aligned the test commands of all three editions with the automated checks (CI), and explained how the measured test counts relate to the minimum counts.
- Codex plugin scripts changed, so you need to approve the hint hook once more after updating.

## Claude Code 0.2.7 (2026-12-17)

Codex `0.2.6+codex.20261217020155` · Antigravity 0.1.6

- The C2PA provenance in Antigravity's original JPG (a record inside the file saying who made it and with what) is gone after saving as PNG or running `--finalize`. The guides of all three editions and the tool guide now describe this limit, observed in 2 real calls. Keep the original JPG separately if you need the provenance.
- No code changed. The Codex edition may ask you to approve the hint hook again after updating.

## Claude Code 0.2.6 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- The [transfer and delivery guide](docs/transfer-and-delivery.en.md) includes a notice for each transfer, a rights checklist for delivery and separate examples for disclosing AI use before work starts and on the finished work. These AI drafts await legal review.
- Claude Code caches the README at installation. This version update delivers the new documentation. The code and the Codex and Antigravity packages are unchanged. No new Codex hook approval is needed.

## Claude Code 0.2.5 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- When you allow remote ComfyUI access with `--allow-remote`, the Claude Code edition explains that the server keeps a copy of the upload. It also warns when HTTP sends data without encryption. The job continues.
- All three guides explain what leaves the computer, which local paths appear in results and which rights to check before delivery.

## Claude Code 0.2.4 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- If saving fails, cleanup removes only job records, instructions, results and previews created by that job. Files stay in place if they were replaced or their identity cannot be checked. Review them before retrying with a new job name or attempt number.
- Updating to this Codex version requires one new approval for the hint hook.

## Claude Code 0.2.3 (2026-12-15)

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.4

- After a failed save, the ComfyUI connector and Antigravity aspect ratio tool check the file number, size and modification time before deleting a file. They keep files whose details changed.
- Hint tests now check both Windows and Linux script paths. Only the documentation changed for Codex.

## Antigravity 0.1.3 (2026-12-14)

Claude Code 0.2.2 · Codex `0.2.4+codex.20261214150716`

- The Antigravity edition now includes a logo, clearing the missing logo notice from `agy plugin validate --strict`. The Claude Code and Codex editions are unchanged.

## Claude Code 0.2.2 (2026-12-14)

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.2

- Preparation, finalisation, preview saves and Antigravity aspect ratio changes stop if the destination is a broken link. The ComfyUI connector uses random temporary filenames and removes only its own files after a failed save.
- GitHub tests now include Python 3.11 and 3.15 and pin each action to a specific commit. Updating to this Codex version requires one new approval for the hint hook.

## Claude Code 0.2.1 (2026-12-12)

Codex `0.2.3+codex.20261211202217` · Antigravity 0.1.1

- All three editions can use Pillow as soon as it is installed on the first run. Preparing two jobs with the same name at once no longer overwrites instructions. `--verify` also refuses to write results through broken links.
- Automated tests now cover environments without Pillow. Updating to this Codex version requires one new approval for the hint hook.

## Claude Code 0.2.0 (2026-12-11)

Codex `0.2.2+codex.20261207224351` · Antigravity 0.1.0

- The Codex edition and its history moved into `codex/`. The new Antigravity edition installs per project. It can add padding before sending an image and crop the result back to its original size.
- A new test compares shared files across the three editions. Claude Code behaviour is unchanged.
