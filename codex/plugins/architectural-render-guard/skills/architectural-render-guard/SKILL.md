---
name: architectural-render-guard
description: Generate or edit architectural renders with Codex built-in image generation and no API key or Gemini. Use for text-to-image, single or multiple reference images, architectural preservation, local RGBA masks, previews, and iterative review.
---

# Architectural Render Guard

Use `<plugin root>/scripts/render_guard.py` for preparation, local previews, masked compositing, and the final manifest. Call Codex's built-in `image_gen` tool between preparation and finalization. Do not invoke an external image API or Gemini.

## Inputs

- With no image, generate a new architectural visualization. Default target composition is 16:9 and requested resolution is 2K.
- With images, image 1 is the edit target. Images 2+ are references for style, materials, and environment only. Preserve the primary image's framing.
- Get the locked building description and desired change. Capture known floor, door, window, entrance, stair, ramp, platform, and sign details. Preserve exact visible text verbatim.
- A mask is an RGBA PNG with the same dimensions as image 1. Transparent pixels are editable; opaque pixels are protected. The finalizer restores protected pixels exactly at the primary image's resolution. Inspect boundaries for seams.

## Workflow

1. Run `python "<plugin root>/scripts/render_guard.py" --init` and `--list-formats` if formats are needed. Confirm that built-in `image_gen` is available in this Codex task. No API key check is required.
2. Inspect each local input with `view_image`. Image 1 is the primary edit target; images 2+ are references only. If the user asks for previews, run `--preview-only --image <paths>`. For editing, obtain the locked building description and requested change.
3. Run `--prepare` with `--prompt` or `--style`, optional `--image`, `--ref-role` (once per reference image), `--mask`, `--edit-area`, `--keep-text`, `--extra`, `--avoid`, `--aspect-ratio`, `--resolution`, `--size`, `--out-dir`, `--prefix`, and `--attempt`. Read the emitted job JSON and prompt file. When references are used, pass `--ref-role` (`lighting`, `mood` or `material`) once per reference image, in the same order as the references (recommended by default; `--ref-take`, `--ref-avoid`, `--ref-source` and `--ref-license` follow the same count, and are kept in the job file and manifest only, never put into the generation instruction). Without it the older wording applies (facade details and composition are allowed), so building form and camera may follow a reference. The default request is 2K 16:9 for generation; automatic edits record the nearest supported ratio as a label only: the generation instruction and the check use image 1's own proportions (an explicit `--aspect-ratio` or `--size` is still checked against the preset). `--size` preserves the original GPT override syntax but is a strict post-generation check, not a native tool setting. For edits the prompt now always carries standard realism wording (neutral light that keeps the light direction of image 1, no added background, skyline, waterfront or reflections, building form, proportions and camera fixed); if a reference sets lighting or mood only the neutral-light line changes. To pin landmarks, pass `--landmarks <file>` with one `name: x=12.5%, y=40%` line each (percent of image 1). **For an interior picture pass `--space interior`** (ask the user if it is not clear which kind it is). It holds only the walls, windows, doors, columns, ceiling, camera view and large furniture positions; tell the user that people's poses and faces, materials and small objects may change naturally. For an exterior pass `--space exterior` or leave it out (the instruction is the same as before). `--space` is only for `--prepare`.
4. Call built-in `image_gen` with the content of the job's `prompt_file` used exactly as the instruction (not an older template), and with the images in order: image 1 (the original) first, references 2+ after it in `--image` order. For local images, pass the job's `tool_call.referenced_image_paths`; for conversation attachments without paths, use the smallest sufficient `num_last_images_to_include`. Never pass both mechanisms. For generation without images, omit both.
5. Run `--finalize --job <job.json> --output <path to built-in result>`; it copies the selected result, applies an RGBA mask locally if supplied, writes a lightweight preview, and writes a manifest with actual dimensions. Do not overwrite a previous attempt. The manifest records `engine` (default `Codex built-in image_gen`; pass `--engine` if another tool drew it), `prompt` (file path and the SHA-256 of the prepared file, not proof of what the generator received), `external_sends` (`planned` count from prepare time; `actual` is always `unknown`, so never report it as a fact about what was sent) and, when the size the generator produced (`generated_size`, kept apart from `final_size`) differs from the original, `source_comparison` plus a `_compare.png` made from the unrestored result (pass `--generated-image <the generator's own PNG>` if the file you give to `--output` was restored or resized afterwards) (aspect ratio kept, never stretched, original untouched).
6. Check `aspect_ratio_pass` (measured on the saved final picture; for a masked edit, finalize already rejects a raw output whose proportions differ from the primary image) and, when `--size` was explicit, `requested_size_pass` (measured on the raw built-in output, so local mask resizing cannot make a native size mismatch pass). A size mismatch is a failed attempt even if the aspect ratio passes. Inspect the preview, then compare the final image with image 1. Reject changes to massing, footprint, floor count, roofline, camera, facade proportions, doors, windows, stairs, ramps, platforms, railings, columns, canopy, balconies, terraces, entrances, or signage unless requested. Check exact visible text, environment, edit area, and mask seams. A passing ratio check does not prove semantic preservation.
7. If rejected, increase `--attempt`, make one targeted correction, generate again, and compare. Accept the first result satisfying the request. Show only the accepted full image unless comparison was requested. Report its actual dimensions and any remaining unverified constraint.

## Before pictures go into a video (`video-check`)

This skill does not make videos. **Before** pictures are handed to a video tool, check every picture that will really go into that video, in order.

1. Write `cuts.json` in the work folder: `{"version": 1, "cuts": [{"image": "out/01.png", "space": "interior", "representative": true}]}`. `space` is the kind the user confirmed (`interior` or `exterior`); each kind has exactly one representative cut, chosen by the user.
2. In the review records (the same format as `render_gate.py review`) put the `sha256` of the file on each record (`check` and `video-check` print it). Write `human_confirmed` **only for what the user actually said they looked at and confirmed**. Never make one up yourself.
3. Run `python "<plugin root>/scripts/render_gate.py" video-check --root "<work folder>" --cuts cuts.json --record reviews.json`. Go on to the video step **only on exit code 0**. On 1, tell the user the cut numbers and reasons and stop. 2 means it could not be judged, so it is not a pass.
4. When reporting: say that the cuts in `ai_only` were **not confirmed by a person**. `user_confirmation_claimed` means "the record says the user confirmed it (who wrote it and whether anyone looked are not verified)". The tool cannot notice a cut left out of the list or a wrongly named kind. Right before the video is run, compare order, kinds, representatives and `sha256` again.

## Limits

No user API key or Gemini is used. The built-in tool is an agent tool, not a Python library; the local CLI alone cannot generate an image. `--list-formats` reports the original GPT reference dimensions, which are not guaranteed native outputs from this tool. Exact native 1K/2K output, streaming partial previews, and semantic geometry preservation cannot be guaranteed through the built-in tool. Local mask compositing guarantees only protected pixels at the primary image's dimensions, not perfect generated alignment inside the editable area. Never present a requested setting as a measured result. If built-in `image_gen` is unavailable, report that this keyless plugin cannot generate in the current Codex task; do not fall back to an API.

- If even one item of a review is unseen (not seen or only partly seen), do not write "all passed" style wording; start with "N unseen left, check before use". `render_gate.py review` has an optional `unseen` key for reason codes, and an empty list is not proof that everything was seen. It is for picture review only and does not make a video or sound review. `av_check.py duration` only gives the length of a video or sound file and whether it has a video or sound stream; it does not mean the video was watched, so do not use it as a video review.

## Showing the drawing/3D overlay picture
When you show the picture of `scripts/plan_compare.py --picture` to the user, explain it briefly next to the picture, in the user's language.
- Red is the drawing, blue the 3D model. Lines are walls, circles doors, squares windows.
- The four boxes at the top left are walls, doors, windows and alignment, in this order. A cross: one side did not read that category, so it is not drawn. A circle: read only in part. A bar in the fourth box: the alignment points do not all name their elements (or a named element has no known place).
- A yellow frame: something was left out.
- **The picture is not a pass.** Widths, thickness, rooms and pairs are not in it.
- To keep it as a file, do not write straight with `>`; follow "To keep a picture" in `plan_compare.py --help`.

If a report has `rounded`, name those wall ids and say that their coordinates or thickness were rounded to 1 mm, so a person should check them.
