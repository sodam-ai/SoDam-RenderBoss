#!/usr/bin/env python3
"""Local ComfyUI connector for SoDam RenderBoss (Claude Code edition).

Runs between `render_guard.py --prepare` and `render_guard.py --finalize`:
it sends the prepared job to a ComfyUI server (local by default), waits for the image and saves
`<job>_raw.png`. Standard library + Pillow only. It never starts ComfyUI, never needs an
API key, talks only to loopback addresses unless --allow-remote is given, and never calls
/interrupt (which could stop somebody else's running job).
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import io
import ipaddress
import json
import math
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import quote, urlencode, urlparse

from PIL import Image, ImageOps

try:
    from . import builtin_guard
except ImportError:
    import builtin_guard

ENV_URL = "RENDERBOSS_COMFY_URL"
DEFAULT_URL = "http://127.0.0.1:8188"
WORKFLOWS = Path(__file__).resolve().parents[1] / "workflows"
EDIT_AREA = 1_048_576          # ~1 megapixel working size for edits (gate 0 ran at ~1.05 MP)
GENERATE_AREA = 1_763_584      # 1328 x 1328, Qwen-Image's native size
MULTIPLE = 16
MAX_REFERENCES = 2             # TextEncodeQwenImageEditPlus accepts image1..image3
MAX_JSON_BYTES = 5 * 1024 * 1024
MAX_IMAGE_BYTES = 256 * 1024 * 1024
RATIO_TOLERANCE = 0.03         # same tolerance render_guard.py --finalize enforces
GENERATE_NEGATIVE = ("low quality, blurry, deformed, distorted perspective, impossible building geometry, "
                     "illegible text, watermark, cartoon")
QUANT_PREFERENCE = ("q6_k", "q8_0", "q5_k", "q4_k")
START_HINT = ("ComfyUI is not reachable. Start ComfyUI yourself (your usual ComfyUI launcher), then retry. "
              "If it listens on another address, pass --comfy-url or set RENDERBOSS_COMFY_URL.")
STILL_WORKS = ["render_guard.py --prepare", "render_guard.py --finalize", "render_guard.py --preview-only",
               "builtin_guard.py --verify"]


class ConnectorError(Exception):
    """A readable failure (server answered badly, model missing, timeout, ...)."""


class ComfyOffline(ConnectorError):
    """No ComfyUI answered at the configured address."""


def is_loopback_host(host: str) -> bool:
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:  # not an IP literal: only the name "localhost" is accepted
        return host == "localhost"


def validate_base_url(url: str, allow_remote: bool = False) -> str:
    if not isinstance(url, str) or not url.strip():
        raise ValueError("ComfyUI address is empty")
    parsed = urlparse(url.strip())
    if parsed.scheme != "http":
        raise ValueError("ComfyUI address must start with http://")
    if parsed.username or parsed.password:
        raise ValueError("ComfyUI address must not contain a user name or password")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment or parsed.params:
        raise ValueError("ComfyUI address must be only host and port, for example http://127.0.0.1:8188")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("ComfyUI address has an invalid port") from exc
    if port == 0:
        raise ValueError("ComfyUI address has an invalid port")
    host = parsed.hostname
    if not host:
        raise ValueError("ComfyUI address has no host")
    loopback = is_loopback_host(host)
    if not loopback and not allow_remote:
        raise ValueError("Only this PC (127.0.0.1 / localhost) is allowed; building images must not leave "
                         "the machine. Use --allow-remote only if you accept that.")
    if not loopback:
        print("warning: Remote ComfyUI uses unencrypted HTTP. Images and prompts may be exposed in transit. "
              "The server keeps copies of uploaded images. Check its input/renderboss folder after use.",
              file=sys.stderr)
    shown = f"[{host}]" if ":" in host else host
    return f"http://{shown}" + (f":{port}" if port else "")


def fit_size(width: int, height: int, area: int = EDIT_AREA, multiple: int = MULTIPLE) -> tuple[int, int]:
    """Working size near `area` pixels, both edges multiples of 16, aspect ratio kept as exactly as possible."""
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive")
    target = width / height
    ideal_w = math.sqrt(area * target)
    best: tuple[float, float, int, int] | None = None
    base = int(ideal_w // multiple)
    for step in range(max(1, base - 6), base + 8):
        candidate_w = step * multiple
        for candidate_h in {max(multiple, round(candidate_w / target / multiple) * multiple),
                            max(multiple, int(candidate_w / target // multiple) * multiple),
                            max(multiple, (int(candidate_w / target // multiple) + 1) * multiple)}:
            error = abs(math.log((candidate_w / candidate_h) / target))
            size_gap = abs(math.log((candidate_w * candidate_h) / area))
            key = (error + 0.02 * size_gap, error, candidate_w, candidate_h)
            if best is None or key < best:
                best = key
    assert best is not None
    if best[1] > RATIO_TOLERANCE / 2:
        raise ValueError("Image proportions are too extreme to keep exactly; crop it to a normal frame first")
    return best[2], best[3]


def load_template(name: str) -> dict:
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise ValueError("Unknown workflow template name")
    path = WORKFLOWS / f"{name}.api.json"
    return json.loads(path.read_text(encoding="utf-8"))


def fill_template(template: dict, values: dict) -> dict:
    """Replace values that are exactly "{{key}}" (type preserved); fail on anything left over."""
    filled = copy.deepcopy(template)
    for node in filled.values():
        for key, value in node["inputs"].items():
            if isinstance(value, str) and "{{" in value:
                match = re.fullmatch(r"\{\{(\w+)\}\}", value)
                if not match or match.group(1) not in values:
                    raise ValueError(f"Workflow placeholder cannot be filled: {value}")
                node["inputs"][key] = values[match.group(1)]
    return filled


def pick_model(available: list[str], needles: list[str], label: str, override: str | None = None) -> str:
    if override:
        if override not in available:
            raise ConnectorError(f"The {label} '{override}' is not installed in ComfyUI")
        return override
    wanted = [needle.lower() for needle in needles]
    found = sorted(name for name in available
                   if all(needle in name.lower().replace("\\", "/") for needle in wanted))
    if not found:
        raise ConnectorError(f"No {label} found in ComfyUI (looked for a name containing: {', '.join(needles)})")
    for quant in QUANT_PREFERENCE:
        for name in found:
            if quant in name.lower():
                return name
    return found[0]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


class ComfyClient:
    def __init__(self, base_url: str, timeout: float = 30, allow_remote: bool = False) -> None:
        self.base = validate_base_url(base_url, allow_remote)
        self.is_local = is_loopback_host(urlparse(self.base).hostname or "")
        self.timeout = timeout
        self.client_id = uuid.uuid4().hex
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def _call(self, method: str, path: str, body: bytes | None = None, headers: dict | None = None,
              limit: int = MAX_JSON_BYTES, timeout: float | None = None) -> bytes:
        request = urllib.request.Request(self.base + path, data=body, method=method, headers=headers or {})
        try:
            # Non-loopback HTTP requires explicit opt-in in validate_base_url.
            with self.opener.open(request, timeout=timeout or self.timeout) as response:
                data = response.read(limit + 1)
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read(2000).decode("utf-8", "replace") if exc.fp else ""
            finally:
                exc.close()
            raise ConnectorError(
                f"ComfyUI answered HTTP {exc.code} for {path}: {self._summarise(detail)} "
                "(check your request settings or the ComfyUI server logs)"
            ) from exc
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as exc:
            raise ComfyOffline(f"{START_HINT} ({type(exc).__name__})") from exc
        if len(data) > limit:
            raise ConnectorError(
                f"ComfyUI answer for {path} is larger than the allowed {limit} bytes "
                "(reduce the job size or inspect the current ComfyUI output directly)"
            )
        return data

    @staticmethod
    def _summarise(text: str) -> str:
        try:
            payload = builtin_guard.parse_json(text, "The error detail")
        except ValueError:  # not JSON, or nested too deeply
            return text[:300].replace("\n", " ")
        if not isinstance(payload, dict):  # a server may answer with a list, a string or a number
            return text[:300].replace("\n", " ")
        parts = []
        error = payload.get("error")
        if isinstance(error, dict):
            parts.append(str(error.get("message") or error.get("type") or "error"))
        elif error:
            parts.append(str(error))
        node_errors = payload.get("node_errors")
        for node_id, info in (list(node_errors.items())[:5] if isinstance(node_errors, dict) else []):
            errors = info.get("errors") if isinstance(info, dict) else None
            for item in (errors[:2] if isinstance(errors, list) else []):
                if isinstance(item, dict):
                    parts.append(f"node {node_id}: {item.get('message')} {str(item.get('details') or '')[:120]}")
        return "; ".join(parts)[:600] or text[:300]

    def _json(self, method: str, path: str, payload: object = None, **kwargs: object) -> object:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"} if body is not None else {}
        data = self._call(method, path, body, headers, **kwargs)
        try:
            return builtin_guard.parse_json(data, "The server answer")
        except builtin_guard.RefusedJSON as exc:
            raise ConnectorError(f"ComfyUI answer for {path} was refused: {exc}") from exc
        except ValueError as exc:
            raise ConnectorError(f"ComfyUI answer for {path} is not JSON; is this really ComfyUI?") from exc

    def check(self) -> dict:
        stats = self._json("GET", "/system_stats")
        system = stats.get("system") if isinstance(stats, dict) else None
        if not isinstance(system, dict):
            raise ConnectorError("The server did not answer like ComfyUI")
        devices = [str(device.get("name", "?")) for device in stats.get("devices", [])
                   if isinstance(device, dict)]
        return {"comfyui_version": str(system.get("comfyui_version", "unknown")), "devices": devices}

    def list_choices(self, node: str, field: str) -> list[str]:
        info = self._json("GET", f"/object_info/{quote(node, safe='')}")
        try:
            spec = info[node]["input"]["required"][field]
        except (KeyError, TypeError) as exc:
            raise ConnectorError(f"ComfyUI does not provide the node {node} (is the needed extension installed?)") from exc
        options = spec[0] if spec and isinstance(spec[0], list) else (
            spec[1].get("options") if len(spec) > 1 and isinstance(spec[1], dict) else None)
        if not isinstance(options, list):
            raise ConnectorError(f"Unexpected choice format for {node}.{field}")
        return [str(item) for item in options]

    def upload(self, png: bytes, subfolder: str = "renderboss") -> str:
        name = f"rb_{uuid.uuid4().hex[:12]}.png"
        boundary = uuid.uuid4().hex
        parts = [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode()
                 for key, value in (("subfolder", subfolder), ("type", "input"), ("overwrite", "false"))]
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
                     "Content-Type: image/png\r\n\r\n".encode() + png + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        data = self._call("POST", "/upload/image", b"".join(parts),
                          {"Content-Type": f"multipart/form-data; boundary={boundary}"}, timeout=120)
        try:
            answer = builtin_guard.parse_json(data, "The server answer")
            stored, folder = answer["name"], answer.get("subfolder", "")
        except builtin_guard.RefusedJSON as exc:
            raise ConnectorError(f"ComfyUI upload answer was refused: {exc}") from exc
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ConnectorError("ComfyUI upload answer was not understood") from exc
        if not isinstance(stored, str) or not stored:
            raise ConnectorError("ComfyUI upload answer had no file name")
        return f"{folder}/{stored}" if folder else stored

    def queue(self, workflow: dict) -> str:
        answer = self._json("POST", "/prompt", {"prompt": workflow, "client_id": self.client_id})
        if not isinstance(answer, dict):
            raise ConnectorError("ComfyUI answer to the job was not understood")
        prompt_id = answer.get("prompt_id")
        if not isinstance(prompt_id, str) or not prompt_id:
            raise ConnectorError("ComfyUI did not return a prompt id")
        if answer.get("node_errors"):
            raise ConnectorError("ComfyUI validation failed: " + self._summarise(json.dumps(answer)))
        return prompt_id

    def cancel_queued(self, prompt_id: str) -> None:
        """Remove only OUR item if it is still waiting. Never /interrupt: that would stop someone else's job."""
        with contextlib.suppress(ConnectorError):
            self._json("POST", "/queue", {"delete": [prompt_id]}, timeout=10)

    def wait(self, prompt_id: str, timeout: float, poll: float = 1.5) -> dict:
        deadline = time.monotonic() + timeout
        while True:
            history = self._json("GET", f"/history/{quote(prompt_id, safe='')}")
            entry = history.get(prompt_id) if isinstance(history, dict) else None
            if isinstance(entry, dict) and entry:
                status = entry.get("status") if isinstance(entry.get("status"), dict) else {}
                if status.get("status_str") == "error":
                    messages = [str(m[1].get("exception_message", m[0])) for m in status.get("messages") or []
                                if isinstance(m, list) and len(m) > 1 and isinstance(m[1], dict)]
                    raise ConnectorError("ComfyUI reported an error: " + ("; ".join(messages)[:500] or "unknown"))
                outputs = entry.get("outputs") if isinstance(entry.get("outputs"), dict) else {}
                for output in outputs.values():
                    for image in (output.get("images") or []) if isinstance(output, dict) else []:
                        if (isinstance(image, dict) and image.get("type") in ("temp", "output")
                                and isinstance(image.get("filename"), str) and image["filename"]):
                            return image
                raise ConnectorError("ComfyUI finished but produced no image")
            if time.monotonic() >= deadline:
                self.cancel_queued(prompt_id)
                raise ConnectorError(f"Timed out after {timeout:g}s waiting for ComfyUI. If it was already running "
                                     "it keeps running on the server; wait for it or stop it in ComfyUI yourself.")
            time.sleep(poll)

    def download(self, image: dict) -> bytes:
        query = urlencode({"filename": image["filename"], "subfolder": image.get("subfolder", ""),
                           "type": image["type"]})
        data = self._call("GET", f"/view?{query}", limit=MAX_IMAGE_BYTES, timeout=120)
        if not data:
            raise ConnectorError("ComfyUI returned an empty (0 byte) image")
        try:
            with Image.open(io.BytesIO(data)) as probe:
                probe.verify()
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise ConnectorError("ComfyUI returned a file that is not a valid image") from exc
        return data


def _png_bytes(path: Path, size: tuple[int, int]) -> bytes:
    with Image.open(path) as file:
        image = ImageOps.exif_transpose(file)
        if image.mode in ("RGBA", "LA") or "transparency" in image.info:
            image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image.convert("RGBA"))
        image = image.convert("RGB").resize(size, Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def _savable(text: str) -> str:
    """Server text goes into the job file; a character UTF-8 cannot hold must not lose the finished image."""
    return text.encode("utf-8", "replace").decode("utf-8")


def load_job(job_path: Path) -> dict:
    job = builtin_guard.parse_job(Path(job_path).read_text(encoding="utf-8"))
    if not isinstance(job, dict):
        raise TypeError("Job file must contain a JSON object")
    for field in ("mode", "images", "target_aspect_ratio", "prompt_file"):
        if field not in job:
            raise ValueError(f"Job file is missing required field: {field}")
    if job["mode"] not in ("generation", "edit"):
        raise ValueError("Job file has an invalid mode")
    if not isinstance(job["images"], list) or not all(isinstance(item, str) for item in job["images"]):
        raise ValueError("Job file images must be a list of paths")
    if job["mode"] == "edit" and not job["images"]:
        raise ValueError("Edit job must include a primary image")
    if job["mode"] == "generation" and job["images"]:
        raise ValueError("Generation job must not include images")
    if job["target_aspect_ratio"] not in builtin_guard.RATIOS:
        raise ValueError("Job file has an invalid target aspect ratio")
    if not isinstance(job["prompt_file"], str):
        raise TypeError("Job file prompt path must be a string")
    builtin_guard.check_job_place(job, Path(job_path))
    return job


def _same_temporary_file(path: Path, made: os.stat_result) -> bool:
    # An inode can be reused immediately after unlink. Compare the flushed file's metadata too.
    current = os.lstat(path)
    # A zero or missing file number cannot identify the file, even if all other fields match.
    if not getattr(made, "st_ino", None) or not getattr(current, "st_ino", None):
        return False
    return (os.path.samestat(made, current)
            and made.st_size == current.st_size
            and made.st_mtime_ns == current.st_mtime_ns
            and (os.name == "nt" or made.st_ctime_ns == current.st_ctime_ns))


def _write_atomic(path: Path, data: bytes) -> None:
    # A name nobody can prepare in advance, opened "only if absent": a fixed "<name>.part" would follow a link
    # left there and write the data into whatever it points at. The name does not grow with the real one, which
    # may already be close to the 255-character limit of a file name.
    temporary = path.with_name(f".tmp-{secrets.token_hex(8)}.part")
    file = temporary.open("xb")  # if this fails, whatever is there belongs to someone else and stays
    made = None
    try:
        with file:
            try:
                file.write(data)
            finally:
                file.flush()
                written = os.fstat(file.fileno())
                if _same_temporary_file(temporary, written):
                    made = written
        if made is None:
            raise OSError("Temporary file changed before replacement")
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            # Delete only what is surely this run's file: not one put there instead, nor one never identified.
            if made is not None and _same_temporary_file(temporary, made):
                temporary.unlink()
        raise


def run_job(job_path: Path, client: ComfyClient, seed: int | None = None, steps: int = 30,
            timeout: float = 900, poll: float = 1.5, unet: str | None = None) -> dict:
    job_path = Path(job_path)
    if not 1 <= steps <= 150:
        raise ValueError("--steps must be between 1 and 150")
    if seed is not None and not 0 <= seed < 2**32:
        raise ValueError("--seed must be between 0 and 4294967295")
    if not math.isfinite(timeout) or timeout <= 0:  # nan/inf would make the wait deadline never trigger
        raise ValueError("--timeout must be positive and finite")
    job = load_job(job_path)
    if len(job["images"]) - 1 > MAX_REFERENCES and job["mode"] == "edit":
        raise ValueError(f"At most {MAX_REFERENCES} reference images are supported besides the primary image")
    prompt_file = Path(job["prompt_file"])
    if not prompt_file.is_file() or prompt_file.stat().st_size > 200_000:
        raise ValueError("Prompt file is missing or too large")
    prompt = prompt_file.read_text(encoding="utf-8")
    for image_path in job["images"]:
        if not Path(image_path).is_file():
            raise ValueError(f"Input image does not exist: {image_path}; "
                             "run --prepare again with its current path and a new --attempt")
    stem = job_path.stem.removesuffix("_job")
    raw_path = job_path.with_name(f"{stem}_raw.png")
    if raw_path.exists():
        raise ValueError(f"Raw output already exists: {raw_path}; prepare a new attempt instead")
    edit = job["mode"] == "edit"
    if edit:
        sizes = [fit_size(*builtin_guard.dimensions(Path(item)), area=EDIT_AREA) for item in job["images"]]
        working = sizes[0]
    else:
        ratio_w, ratio_h = (int(part) for part in job["target_aspect_ratio"].split(":"))
        working = fit_size(ratio_w, ratio_h, area=GENERATE_AREA)
    unet_needles = ["qwen-image-edit-2511", ".gguf"] if edit else ["qwen-image-2512", ".gguf"]
    started = time.monotonic()
    version = client.check()["comfyui_version"]
    chosen_unet = pick_model(client.list_choices("UnetLoaderGGUF", "unet_name"), unet_needles,
                             "Qwen image model", unet)
    values = {
        "unet_name": chosen_unet,
        "clip_name": pick_model(client.list_choices("CLIPLoader", "clip_name"), ["qwen_2.5_vl_7b"], "text encoder"),
        "vae_name": pick_model(client.list_choices("VAELoader", "vae_name"), ["qwen_image_vae"], "VAE"),
        "prompt": prompt,
        "seed": seed if seed is not None else secrets.randbelow(2**32),
        "steps": steps,
    }
    if edit:
        uploaded = [client.upload(_png_bytes(Path(path), size)) for path, size in zip(job["images"], sizes, strict=True)]
        values["image"] = uploaded[0]
        workflow = fill_template(load_template("qwen-image-edit-2511"), values)
        for offset, name in enumerate(uploaded[1:], start=2):
            node_id = str(20 + offset - 1)
            workflow[node_id] = {"class_type": "LoadImage", "inputs": {"image": name}}
            for encoder in ("9", "13"):
                workflow[encoder]["inputs"][f"image{offset}"] = [node_id, 0]
    else:
        values.update({"negative": GENERATE_NEGATIVE, "width": working[0], "height": working[1]})
        workflow = fill_template(load_template("qwen-image-2512"), values)
    prompt_id = client.queue(workflow)
    try:
        image = client.wait(prompt_id, timeout, poll)
    except KeyboardInterrupt:
        client.cancel_queued(prompt_id)
        raise
    data = client.download(image)
    with Image.open(io.BytesIO(data)) as produced:
        raw_size = produced.size
    error = abs(math.log((raw_size[0] / raw_size[1]) / (working[0] / working[1])))
    if error > RATIO_TOLERANCE:
        raise ConnectorError(f"ComfyUI returned {raw_size[0]}x{raw_size[1]}, which "
                             "does not match the requested proportions "
                             f"{working[0]}x{working[1]}; nothing was saved")
    _write_atomic(raw_path, data)  # from here on nothing may depend on the server: a failure would block retries
    job["engine"] = _savable(f"ComfyUI {version} / {chosen_unet}")
    # A loopback server keeps everything on this PC: nothing is planned to leave it. A remote one (--allow-remote)
    # receives every image of this call (the mask is not uploaded); a client that cannot say where it is stays unknown.
    local = getattr(client, "is_local", None)
    job["planned_external_sends"] = "unknown" if local is None else 0 if local else len(job["images"])
    job["generation"] = {"backend": "comfyui", "workflow": "qwen-image-edit-2511" if edit else "qwen-image-2512",
                         "unet": _savable(chosen_unet), "seed": values["seed"], "steps": steps,
                         "working_size": list(working), "raw_output": str(raw_path.resolve()),
                         "elapsed_seconds": round(time.monotonic() - started, 1)}
    job["review_status"] = "generated_pending_finalize"
    _write_atomic(job_path, json.dumps(job, ensure_ascii=False, indent=2).encode("utf-8"))
    return {"ok": True, "mode": job["mode"], "raw_output": str(raw_path.resolve()),
            "raw_size": list(raw_size), "working_size": list(working), "seed": values["seed"],
            "engine": job["engine"], "elapsed_seconds": job["generation"]["elapsed_seconds"],
            "next_step": f"render_guard.py --finalize --job {job_path} --output {raw_path}"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--check", action="store_true", help="Is ComfyUI reachable?")
    actions.add_argument("--run", action="store_true", help="Generate the image for --job")
    parser.add_argument("--job", type=Path)
    parser.add_argument("--comfy-url", default=os.environ.get(ENV_URL, DEFAULT_URL))
    parser.add_argument("--allow-remote", action="store_true")
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--timeout", type=float, default=900)
    parser.add_argument("--unet", default=None, help="Exact model name as ComfyUI lists it")
    args = parser.parse_args()
    try:
        client = ComfyClient(args.comfy_url, allow_remote=args.allow_remote)
        if args.check:
            result = {"ok": True, **client.check()}
        else:
            if not args.job:
                raise ValueError("--run requires --job")
            result = run_job(args.job, client, seed=args.seed, steps=args.steps,
                             timeout=args.timeout, unet=args.unet)
    except ComfyOffline as exc:
        builtin_guard.emit_json({"ok": False, "offline": True, "message": str(exc), "still_works": STILL_WORKS})
        return 3
    except (ValueError, TypeError, OSError, ConnectorError, json.JSONDecodeError,
            Image.DecompressionBombError) as exc:
        parser.error(str(exc))
    builtin_guard.emit_json(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
