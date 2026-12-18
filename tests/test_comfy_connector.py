"""Tests for the ComfyUI connector, run against an in-process mock ComfyUI server (no GPU, no real ComfyUI)."""

from __future__ import annotations

import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from PIL import Image

from scripts import comfy_connector as cc

ROOT = Path(__file__).resolve().parents[1]
RENDER_GUARD = ROOT / "scripts" / "render_guard.py"
CONNECTOR = ROOT / "scripts" / "comfy_connector.py"

MODELS = {
    "UnetLoaderGGUF": ("unet_name", ["Qwen_Image\\qwen-image-2512-Q6_K.gguf",
                                     "Qwen_Image\\qwen-image-edit-2511-Q6_K.gguf"]),
    "CLIPLoader": ("clip_name", ["Qwen\\qwen_2.5_vl_7b_fp8_scaled.safetensors"]),
    "VAELoader": ("vae_name", ["Qwen\\qwen_image_vae.safetensors"]),
}


class MockComfy:
    """Minimal ComfyUI look-alike. Output size equals the size of the last uploaded image (or the latent size)."""

    def __init__(self, **options: object) -> None:
        self.options = options
        self.log: list[tuple[str, str]] = []
        self.uploads: list[bytes] = []
        self.upload_names: list[str] = []
        self.prompts: list[dict] = []
        self.queue_deletes: list[list[str]] = []
        self.output_size = (640, 360)
        self.sizes: dict[str, tuple[int, int]] = {}
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: object) -> None:  # silence
                pass

            def reply(self, status: int, payload: object = None, raw: bytes | None = None,
                      headers: dict | None = None) -> None:
                body = raw if raw is not None else json.dumps(payload).encode("utf-8")
                self.send_response(status)
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                url = urlparse(self.path)
                mock.log.append(("GET", url.path))
                if mock.options.get("redirect"):
                    self.reply(302, headers={"Location": "http://127.0.0.1:9/evil"}, raw=b"")
                elif url.path == "/system_stats":
                    if mock.options.get("bad_stats"):
                        self.reply(200, raw=b"<html>not comfy</html>")
                    else:
                        self.reply(200, {"system": {"comfyui_version": mock.options.get("version", "0.39.0"),
                                                    "argv": ["secret-path"]},
                                         "devices": [{"name": "cuda:0 RTX 4090", "type": "cuda"}]})
                elif url.path.startswith("/object_info/"):
                    node = url.path.rsplit("/", 1)[1]
                    if node not in MODELS:
                        self.reply(200, {})
                        return
                    field, names = MODELS[node]
                    if mock.options.get("combo_format"):
                        spec = ["COMBO", {"options": names}]
                    else:
                        spec = [names]
                    self.reply(200, {node: {"input": {"required": {field: spec}}}})
                elif url.path.startswith("/history/"):
                    prompt_id = url.path.rsplit("/", 1)[1]
                    if mock.options.get("never_done"):
                        self.reply(200, {})
                    elif mock.options.get("history_error"):
                        self.reply(200, {prompt_id: {"status": {"status_str": "error", "messages": [
                            ["execution_error", {"exception_message": "CUDA out of memory"}]]}, "outputs": {}}})
                    elif mock.options.get("odd_outputs"):
                        self.reply(200, {prompt_id: {"status": "weird", "outputs": {"30": "oops", "31": ["x"]}}})
                    elif mock.options.get("no_images"):
                        self.reply(200, {prompt_id: {"status": {"status_str": "success"}, "outputs": {}}})
                    else:
                        self.reply(200, {prompt_id: {"status": {"status_str": "success"}, "outputs": {
                            "30": {"images": [{"filename": "ComfyUI_temp_00001_.png",
                                               "subfolder": "", "type": "temp"}]}}}})
                elif url.path == "/view":
                    query = parse_qs(url.query)
                    mock.log.append(("VIEW", query.get("type", [""])[0]))
                    if mock.options.get("zero_byte"):
                        self.reply(200, raw=b"")
                    elif mock.options.get("garbage"):
                        self.reply(200, raw=b"this is not an image")
                    else:
                        buffer = io.BytesIO()
                        Image.new("RGB", mock.output_size, (90, 140, 200)).save(buffer, "PNG")
                        self.reply(200, raw=buffer.getvalue())
                else:
                    self.reply(404, {"error": "not found"})

            def do_POST(self) -> None:
                url = urlparse(self.path)
                mock.log.append(("POST", url.path))
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length)
                if url.path == "/upload/image":
                    boundary = self.headers["Content-Type"].split("boundary=")[1].encode()
                    subfolder, name, data = "", "", b""
                    for part in body.split(b"--" + boundary):
                        if b'name="image"' in part:
                            head, _, rest = part.partition(b"\r\n\r\n")
                            name = re.search(rb'filename="([^"]+)"', head).group(1).decode()
                            data = rest[:-2] if rest.endswith(b"\r\n") else rest
                        elif b'name="subfolder"' in part:
                            subfolder = part.partition(b"\r\n\r\n")[2].strip().decode()
                    mock.uploads.append(data)
                    mock.upload_names.append(f"{subfolder}/{name}" if subfolder else name)
                    with Image.open(io.BytesIO(data)) as uploaded:
                        mock.sizes[mock.upload_names[-1]] = uploaded.size
                    self.reply(200, {"name": name, "subfolder": subfolder, "type": "input"})
                elif url.path == "/prompt":
                    payload = json.loads(body)
                    mock.prompts.append(payload)
                    problems = mock.validate(payload["prompt"])
                    workflow = payload["prompt"]
                    if "11" in workflow:  # text-to-image: output = latent size
                        mock.output_size = (workflow["11"]["inputs"]["width"], workflow["11"]["inputs"]["height"])
                    elif "20" in workflow:  # edit: output = size of image1 (the primary image)
                        mock.output_size = mock.sizes.get(workflow["20"]["inputs"]["image"], mock.output_size)
                    if mock.options.get("prompt_error") or problems:
                        self.reply(400, {"error": {"type": "prompt_outputs_failed_validation",
                                                   "message": "Prompt outputs failed validation"},
                                         "node_errors": {"4": {"errors": [{"message": "Value not in list",
                                                                            "details": "; ".join(problems)}]}}})
                    else:
                        self.reply(200, {"prompt_id": "pid-1", "number": 1, "node_errors": {}})
                elif url.path == "/queue":
                    mock.queue_deletes.append(json.loads(body).get("delete", []))
                    self.reply(200, {})
                else:  # includes /interrupt, which the connector must never call
                    self.reply(200, {})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def validate(self, workflow: dict) -> list[str]:
        problems = []
        text = json.dumps(workflow)
        if "{{" in text:
            problems.append("unfilled placeholder")
        for node_id, node in workflow.items():
            for value in node["inputs"].values():
                is_link = isinstance(value, list) and len(value) == 2 and isinstance(value[0], str)
                if is_link and value[0] not in workflow:
                    problems.append(f"node {node_id} links to missing node {value[0]}")
            if node["class_type"] in MODELS:
                field, names = MODELS[node["class_type"]]
                if node["inputs"].get(field) not in names:
                    problems.append(f"{field} not in list")
            if node["class_type"] == "LoadImage" and node["inputs"]["image"] not in self.upload_names:
                problems.append("image was not uploaded")
        return problems

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def __enter__(self):
        """Start the mock server (returns self)."""
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()


def run_cli(script: Path, *args: object, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", check=False,
                          env={**os.environ, **env} if env else None)


def make_building(path: Path, size: tuple[int, int] = (1672, 941)) -> None:
    image = Image.new("RGB", size, (200, 190, 170))
    image.paste((120, 120, 130), (size[0] // 4, size[1] // 5, size[0] * 3 // 4, size[1] * 9 // 10))
    image.save(path)


def prepare_job(root: Path, *extra: object, image: Path | None = None, prefix: str = "case") -> Path:
    args = ["--prepare", "--out-dir", root / "out", "--prefix", prefix]
    if image is not None:
        args += ["--image", image, "--locked-subject", "two-storey building",
                 "--style", "warm evening light"]
    else:
        args += ["--prompt", "a small timber cabin in a forest, golden hour"]
    done = run_cli(RENDER_GUARD, *args, *extra)
    assert done.returncode == 0, done.stderr
    return Path(json.loads(done.stdout)["job_file"])


class BaseUrlTests(unittest.TestCase):
    def test_accepts_loopback_addresses(self) -> None:
        for url in ("http://127.0.0.1:8188", "http://localhost:8188/", "http://[::1]:8188",
                    "http://127.0.0.1", "http://127.0.0.2:8188", "http://LOCALHOST:8188"):
            with self.subTest(url=url):
                self.assertFalse(cc.validate_base_url(url).endswith("/"))

    def test_rejects_remote_credentials_and_odd_schemes(self) -> None:
        for url in ("http://example.com:8188", "http://192.168.0.5:8188", "https://127.0.0.1:8188",
                    "ftp://127.0.0.1", "http://user:pw@127.0.0.1:8188", "127.0.0.1:8188", "",
                    "http://127.0.0.1:99999", "http://127.0.0.1:8188/path?x=1",
                    "http://127.300.1.1:8188", "http://127.0.0.1.1:8188", "http://127.0.0.1.evil.com:8188",
                    "http://localhost.evil.com", "http://0.0.0.0:8188", "http://999.1.1.1",
                    "http://127.0.0.1:0", "http://localhost:0"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                cc.validate_base_url(url)

    def test_remote_needs_explicit_opt_in(self) -> None:
        self.assertEqual(cc.validate_base_url("http://192.168.0.5:8188", allow_remote=True),
                         "http://192.168.0.5:8188")


class SizeTests(unittest.TestCase):
    def test_working_size_keeps_aspect_and_multiple_of_16(self) -> None:
        for source in ((1672, 941), (941, 1672), (1000, 1000), (3000, 1000), (4000, 3000), (500, 333)):
            with self.subTest(source=source):
                width, height = cc.fit_size(*source, area=1_048_576)
                self.assertEqual((width % 16, height % 16), (0, 0))
                self.assertLess(abs(math.log((width / height) / (source[0] / source[1]))), 0.02)
                self.assertTrue(0.8 * 1_048_576 <= width * height <= 1.2 * 1_048_576, (width, height))

    def test_gate0_case_is_not_distorted(self) -> None:
        """Gate 0 measured 1672x941 -> 1392x752 (ratio 1.777 -> 1.851); the working size must not do that."""
        width, height = cc.fit_size(1672, 941, area=1_048_576)
        self.assertLess(abs(width / height - 1672 / 941), 0.02)

    def test_rejects_degenerate_input(self) -> None:
        for source in ((0, 10), (10, 0), (-5, 5)):
            with self.subTest(source=source), self.assertRaises(ValueError):
                cc.fit_size(*source, area=1_048_576)

    def test_extreme_ratio_is_refused_instead_of_distorted(self) -> None:
        with self.assertRaises(ValueError):
            cc.fit_size(20000, 100, area=1_048_576)


class TemplateTests(unittest.TestCase):
    def test_fill_preserves_types(self) -> None:
        filled = cc.fill_template({"a": {"inputs": {"seed": "{{seed}}", "name": "{{n}}"}}},
                                  {"seed": 7, "n": "x"})
        self.assertEqual(filled["a"]["inputs"], {"seed": 7, "name": "x"})

    def test_user_text_that_looks_like_a_placeholder_is_kept_verbatim(self) -> None:
        filled = cc.fill_template({"a": {"inputs": {"prompt": "{{prompt}}"}}}, {"prompt": "draw {{seed}} please"})
        self.assertEqual(filled["a"]["inputs"]["prompt"], "draw {{seed}} please")

    def test_unknown_or_leftover_placeholders_fail(self) -> None:
        with self.assertRaises(ValueError):
            cc.fill_template({"a": {"inputs": {"v": "{{missing}}"}}}, {})
        with self.assertRaises(ValueError):
            cc.fill_template({"a": {"inputs": {"v": "pre {{x}} post"}}}, {"x": 1})

    def test_shipped_templates_load_and_have_all_placeholders_covered(self) -> None:
        for name, keys in (("qwen-image-edit-2511", {"clip_name", "vae_name", "unet_name", "image",
                                                      "prompt", "seed", "steps"}),
                           ("qwen-image-2512", {"clip_name", "vae_name", "unet_name", "prompt", "negative",
                                                "width", "height", "seed", "steps"})):
            with self.subTest(name=name):
                template = cc.load_template(name)
                found = set(re.findall(r"\{\{(\w+)\}\}", json.dumps(template)))
                self.assertEqual(found, keys)

    def test_edit_template_does_not_use_the_aspect_changing_scaler(self) -> None:
        text = json.dumps(cc.load_template("qwen-image-edit-2511"))
        self.assertNotIn("FluxKontextImageScale", text)


class ModelPickTests(unittest.TestCase):
    def test_override_must_exist(self) -> None:
        names = ["a\\x.gguf", "b\\y.gguf"]
        self.assertEqual(cc.pick_model(names, ["x"], override="b\\y.gguf", label="unet"), "b\\y.gguf")
        with self.assertRaises(cc.ConnectorError):
            cc.pick_model(names, ["x"], override="nope.gguf", label="unet")

    def test_picks_preferred_quantization(self) -> None:
        names = ["Q\\qwen-image-edit-2511-Q4_K_M.gguf", "Q\\qwen-image-edit-2511-Q6_K.gguf",
                 "Q\\qwen-image-2512-Q6_K.gguf"]
        self.assertEqual(cc.pick_model(names, ["qwen-image-edit-2511", ".gguf"], label="unet"),
                         "Q\\qwen-image-edit-2511-Q6_K.gguf")

    def test_missing_model_message_names_what_is_needed(self) -> None:
        with self.assertRaises(cc.ConnectorError) as raised:
            cc.pick_model(["other.gguf"], ["qwen-image-edit-2511"], label="edit model")
        self.assertIn("qwen-image-edit-2511", str(raised.exception))


class ClientTests(unittest.TestCase):
    def test_error_summary_survives_unexpected_json_shapes(self) -> None:
        """Found by the independent Codex review: a JSON body that was not the expected object crashed with AttributeError."""
        for body in ("[]", '"x"', "123", "null", "true", '{"error": []}', '{"node_errors": []}',
                     '{"node_errors": {"1": []}}', '{"node_errors": {"1": {"errors": [1]}}}',
                     '{"node_errors": {"1": {"errors": "boom"}}}', "[" * 1000 + "]" * 1000):
            with self.subTest(body=body):
                self.assertIsInstance(cc.ComfyClient._summarise(body), str)
        self.assertIn("bad prompt", cc.ComfyClient._summarise('{"error": {"message": "bad prompt"}}'))
        self.assertIn("missing node", cc.ComfyClient._summarise(
            '{"node_errors": {"7": {"errors": [{"message": "missing node", "details": "x"}]}}}'))

    def test_check_reports_version_and_devices_without_leaking_paths(self) -> None:
        with MockComfy() as mock:
            info = cc.ComfyClient(mock.base).check()
        self.assertEqual(info["comfyui_version"], "0.39.0")
        self.assertIn("RTX 4090", info["devices"][0])
        self.assertNotIn("secret-path", json.dumps(info))

    def test_offline_server_is_reported_as_offline(self) -> None:
        with MockComfy() as mock:
            base = mock.base
        with self.assertRaises(cc.ComfyOffline):
            cc.ComfyClient(base, timeout=2).check()

    def test_non_comfyui_answer_is_rejected(self) -> None:
        with MockComfy(bad_stats=True) as mock, self.assertRaises(cc.ConnectorError):
            cc.ComfyClient(mock.base).check()

    def test_redirects_are_not_followed(self) -> None:
        with MockComfy(redirect=True) as mock, self.assertRaises(cc.ConnectorError):
            cc.ComfyClient(mock.base).check()

    def test_model_lists_support_both_object_info_formats(self) -> None:
        for combo in (False, True):
            with self.subTest(combo=combo), MockComfy(combo_format=combo) as mock:
                names = cc.ComfyClient(mock.base).list_choices("UnetLoaderGGUF", "unet_name")
                self.assertEqual(len(names), 2)

    def test_remote_url_is_refused_before_any_network_call(self) -> None:
        with self.assertRaises(ValueError):
            cc.ComfyClient("http://example.com:8188")


class RunJobTests(unittest.TestCase):
    def run_job(self, job: Path, mock: MockComfy, **kwargs: object) -> dict:
        kwargs.setdefault("poll", 0.01)
        kwargs.setdefault("timeout", 20)
        return cc.run_job(job, cc.ComfyClient(mock.base, timeout=5), **kwargs)

    def test_edit_keeps_aspect_ratio_and_updates_job(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            source = root / "building.png"
            make_building(source)
            job = prepare_job(root, image=source)
            result = self.run_job(job, mock, seed=123, steps=8)
            raw = Path(result["raw_output"])
            self.assertTrue(raw.is_file())
            with Image.open(raw) as image:
                width, height = image.size
            self.assertLess(abs(width / height - 1672 / 941), 0.02)
            self.assertEqual((width % 16, height % 16), (0, 0))
            self.assertTrue(re.fullmatch(r"renderboss/[A-Za-z0-9_.-]+\.png", mock.upload_names[0]))
            self.assertNotIn("building", mock.upload_names[0])  # original file name is not sent
            sent = mock.prompts[0]["prompt"]
            self.assertEqual(sent["15"]["inputs"]["seed"], 123)
            self.assertEqual(sent["15"]["inputs"]["steps"], 8)
            self.assertIn("warm evening light", sent["13"]["inputs"]["prompt"])
            self.assertNotIn("/interrupt", [path for _, path in mock.log])
            saved = json.loads(job.read_text(encoding="utf-8"))
            self.assertIn("ComfyUI", saved["engine"])
            self.assertEqual(saved["generation"]["seed"], 123)
            self.assertEqual(saved["review_status"], "generated_pending_finalize")
            self.assertEqual(saved["planned_external_sends"], 0, "a local server: nothing is planned to leave this PC")
            self.assertNotIn("127.0.0.1", job.read_text(encoding="utf-8"))

    def test_planned_sends_follow_where_the_server_is(self) -> None:
        self.assertTrue(cc.ComfyClient("http://127.0.0.1:8188").is_local)
        self.assertFalse(cc.ComfyClient("http://192.168.0.5:8188", allow_remote=True).is_local)
        for label, local, expected in (("loopback", True, 0), ("remote", False, 1), ("client cannot say", None, "unknown")):
            with self.subTest(server=label), tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
                root = Path(folder)
                source = root / "building.png"
                make_building(source)
                job = prepare_job(root, image=source)
                client = cc.ComfyClient(mock.base, timeout=5)
                client.is_local = local  # the mock listens on loopback; this stands in for --allow-remote
                cc.run_job(job, client, seed=1, steps=4)
                self.assertEqual(json.loads(job.read_text(encoding="utf-8"))["planned_external_sends"], expected)

    def test_generation_uses_requested_ratio(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            job = prepare_job(root, "--aspect-ratio", "4:3")
            result = self.run_job(job, mock, seed=5, steps=6)
            latent = mock.prompts[0]["prompt"]["11"]["inputs"]
            self.assertEqual((latent["width"] % 16, latent["height"] % 16), (0, 0))
            self.assertLess(abs(math.log((latent["width"] / latent["height"]) / (4 / 3))), 0.02)
            self.assertEqual(result["mode"], "generation")

    def test_masked_edit_survives_finalize_with_protected_pixels_untouched(self) -> None:
        """End-to-end regression for the gate-0 ratio problem: connector output must pass render_guard --finalize."""
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            source = root / "building.png"
            make_building(source)
            mask = Image.new("RGBA", (1672, 941), (0, 0, 0, 255))
            mask.paste((0, 0, 0, 0), (0, 0, 1672, 300))  # top band editable (sky)
            mask_path = root / "mask.png"
            mask.save(mask_path)
            job = prepare_job(root, "--mask", mask_path, image=source)
            result = self.run_job(job, mock, seed=1, steps=4)
            done = run_cli(RENDER_GUARD, "--finalize", "--job", job, "--output", result["raw_output"])
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            manifest = json.loads(done.stdout)
            self.assertTrue(manifest["mask_applied_locally"])
            self.assertTrue(manifest["aspect_ratio_pass"])
            self.assertIn("ComfyUI", manifest["engine"])
            with Image.open(manifest["outputs"]["gpt"]) as final, Image.open(source) as original:
                self.assertEqual(final.size, original.size)
                self.assertEqual(final.convert("RGB").getpixel((800, 700)), original.getpixel((800, 700)))

    def test_masked_edit_of_an_odd_ratio_photo_passes_finalize(self) -> None:
        """Same photo size as the live test (531x376): the masked path must accept the photo's own proportions too."""
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            source = root / "building.png"
            make_building(source, (531, 376))
            mask = Image.new("RGBA", (531, 376), (0, 0, 0, 255))
            mask.paste((0, 0, 0, 0), (0, 0, 531, 120))  # top band editable (sky)
            mask_path = root / "mask.png"
            mask.save(mask_path)
            job = prepare_job(root, "--mask", mask_path, image=source)
            result = self.run_job(job, mock, seed=1, steps=4)
            done = run_cli(RENDER_GUARD, "--finalize", "--job", job, "--output", result["raw_output"])
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            manifest = json.loads(done.stdout)
            self.assertTrue(manifest["mask_applied_locally"])
            self.assertTrue(manifest["aspect_ratio_pass"])
            with Image.open(manifest["outputs"]["gpt"]) as final, Image.open(source) as original:
                self.assertEqual(final.size, original.size)
                self.assertEqual(final.convert("RGB").getpixel((300, 300)), original.getpixel((300, 300)))

    def test_photo_with_an_odd_ratio_passes_finalize_end_to_end(self) -> None:
        """Found in a live test: 531x376 (ratio 1.412) is ~6% from the nearest preset (4:3 = 1.333).

        The edit keeps the photo's own proportions, so finalize must check against the photo, not the preset;
        otherwise a perfectly good result is reported as an error after the 2-minute generation.
        """
        for size in ((531, 376), (1414, 1000), (1000, 1414)):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
                root = Path(folder)
                source = root / "building.png"
                make_building(source, size)
                job = prepare_job(root, image=source)
                result = self.run_job(job, mock, seed=1, steps=4)
                done = run_cli(RENDER_GUARD, "--finalize", "--job", job, "--output", result["raw_output"])
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                manifest = json.loads(done.stdout)
                self.assertTrue(manifest["aspect_ratio_pass"])
                self.assertEqual(manifest["errors"], [])

    def test_explicit_ratio_that_an_edit_cannot_honour_is_still_flagged(self) -> None:
        """The relaxation applies only to the automatic ratio: an explicit --aspect-ratio stays strict."""
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            source = root / "square.png"
            make_building(source, (1000, 1000))
            job = prepare_job(root, "--aspect-ratio", "16:9", image=source)
            result = self.run_job(job, mock, seed=1, steps=4)
            done = run_cli(RENDER_GUARD, "--finalize", "--job", job, "--output", result["raw_output"])
            self.assertNotEqual(done.returncode, 0)
            self.assertFalse(json.loads(done.stdout)["aspect_ratio_pass"])

    def test_reference_images_are_uploaded_and_wired(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            source, reference = root / "a.png", root / "b.png"
            make_building(source)
            make_building(reference, (800, 600))
            args = ["--prepare", "--out-dir", root / "out", "--prefix", "refcase", "--image", source, reference,
                    "--locked-subject", "building", "--style", "match the reference materials"]
            job = Path(json.loads(run_cli(RENDER_GUARD, *args).stdout)["job_file"])
            self.run_job(job, mock, seed=2, steps=4)
            sent = mock.prompts[0]["prompt"]
            self.assertEqual(len(mock.uploads), 2)
            self.assertIn("image2", sent["13"]["inputs"])
            self.assertIn("image2", sent["9"]["inputs"])

    def test_too_many_reference_images_are_refused(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            images = []
            for index in range(4):
                path = root / f"i{index}.png"
                make_building(path, (400, 300))
                images.append(path)
            args = ["--prepare", "--out-dir", root / "out", "--prefix", "many", "--image", *images,
                    "--locked-subject", "b", "--style", "s"]
            job = Path(json.loads(run_cli(RENDER_GUARD, *args).stdout)["job_file"])
            with self.assertRaises(ValueError):
                self.run_job(job, mock)
            self.assertEqual(mock.uploads, [])

    def test_server_validation_error_is_summarised(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy(prompt_error=True) as mock:
            job = prepare_job(Path(folder))
            with self.assertRaises(cc.ConnectorError) as raised:
                self.run_job(job, mock)
            self.assertIn("validation", str(raised.exception).lower())

    def test_non_finite_or_non_positive_timeout_is_rejected_before_anything_is_sent(self) -> None:
        """Found by the independent Codex review: nan and inf passed the '> 0' check, so the wait never timed out."""
        for value in (float("nan"), float("inf"), float("-inf"), 0.0, -1.0):
            with self.subTest(timeout=value), tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
                job = prepare_job(Path(folder))
                with self.assertRaises(ValueError):
                    self.run_job(job, mock, timeout=value)
                self.assertEqual(mock.log, [])  # nothing at all was sent to the server
                self.assertEqual(mock.uploads, [])

    def test_execution_error_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy(history_error=True) as mock:
            job = prepare_job(Path(folder))
            with self.assertRaises(cc.ConnectorError) as raised:
                self.run_job(job, mock)
            self.assertIn("CUDA out of memory", str(raised.exception))

    def test_zero_byte_and_corrupt_outputs_are_rejected(self) -> None:
        for option in ("zero_byte", "garbage", "no_images", "odd_outputs"):
            with self.subTest(option=option), tempfile.TemporaryDirectory() as folder, \
                    MockComfy(**{option: True}) as mock:
                job = prepare_job(Path(folder))
                with self.assertRaises(cc.ConnectorError):
                    self.run_job(job, mock)
                self.assertEqual(list(Path(folder).glob("out/*_raw.png")), [])

    def test_timeout_removes_only_our_queue_item_and_never_interrupts(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy(never_done=True) as mock:
            job = prepare_job(Path(folder))
            with self.assertRaises(cc.ConnectorError) as raised:
                self.run_job(job, mock, timeout=0.3)
            self.assertIn("timed out", str(raised.exception).lower())
            self.assertEqual(mock.queue_deletes, [["pid-1"]])
            self.assertNotIn("/interrupt", [path for _, path in mock.log])

    def test_keyboard_interrupt_removes_only_our_queue_item(self) -> None:
        """Ctrl+C while waiting must not leave our job queued on the user's ComfyUI (and still never /interrupt)."""
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder, MockComfy(never_done=True) as mock:
            job = prepare_job(Path(folder))
            with patch.object(cc.time, "sleep", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                self.run_job(job, mock, timeout=30)
            self.assertEqual(mock.queue_deletes, [["pid-1"]])
            self.assertNotIn("/interrupt", [path for _, path in mock.log])

    def test_existing_raw_output_is_never_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            job = prepare_job(Path(folder))
            raw = job.with_name(job.stem.removesuffix("_job") + "_raw.png")
            raw.write_bytes(b"keep me")
            with self.assertRaises(ValueError):
                self.run_job(job, mock)
            self.assertEqual(raw.read_bytes(), b"keep me")
            self.assertEqual(mock.prompts, [])

    def test_invalid_parameters_are_rejected_before_network(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            job = prepare_job(Path(folder))
            for kwargs in ({"steps": 0}, {"steps": 1000}, {"seed": -1}, {"seed": 2**40}, {"timeout": 0},
                           {"timeout": -3}):
                with self.subTest(**kwargs), self.assertRaises(ValueError):
                    self.run_job(job, mock, **kwargs)
            self.assertEqual(mock.log, [])

    def test_malformed_job_files_fail_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            for name, content in (("empty", "{}"), ("list", "[]"), ("junk", "not json"),
                                  ("badmode", json.dumps({"mode": "x", "images": [], "prompt_file": "p",
                                                           "target_aspect_ratio": "16:9"}))):
                job = root / f"{name}_job.json"
                job.write_text(content, encoding="utf-8")
                with self.subTest(name=name), self.assertRaises((ValueError, TypeError)):
                    self.run_job(job, mock)
            self.assertEqual(mock.log, [])

    def test_model_choice_comes_from_the_server_list(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder)
            source = root / "b.png"
            make_building(source, (800, 600))
            job = prepare_job(root, image=source)
            self.run_job(job, mock, seed=1, steps=4)
            unet = mock.prompts[0]["prompt"]["4"]["inputs"]["unet_name"]
            self.assertIn("edit-2511", unet)
            job2 = prepare_job(root, prefix="gen2")
            self.run_job(job2, mock, seed=1, steps=4)
            self.assertIn("2512", mock.prompts[1]["prompt"]["4"]["inputs"]["unet_name"])


class CliTests(unittest.TestCase):
    def test_remote_http_warns_before_check_without_changing_json(self) -> None:
        for host in ("example.invalid", "192.0.2.1", "[2001:db8::1]", "localhost", "127.0.0.2", "[::1]"):
            remote = host not in ("localhost", "127.0.0.2", "[::1]")
            args = ["comfy_connector.py", "--check", "--comfy-url", f"http://{host}:8188", "--allow-remote"]
            out, err = io.StringIO(), io.StringIO()

            def check(remote=remote, err=err):
                if remote:
                    self.assertIn("unencrypted HTTP", err.getvalue())
                    self.assertIn("copies", err.getvalue())
                    self.assertIn("server", err.getvalue())
                return {}

            with (
                self.subTest(host=host),
                patch.object(sys, "argv", args),
                patch.object(cc.ComfyClient, "check", side_effect=check),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
            ):
                self.assertEqual(cc.main(), 0)
                self.assertEqual(json.loads(out.getvalue()), {"ok": True})
                self.assertEqual(err.getvalue().count("warning:"), int(remote))
                if not remote:
                    self.assertEqual(err.getvalue(), "")

    def test_cp949_console_with_unprintable_path_character_still_succeeds(self) -> None:
        cp949 = {"PYTHONIOENCODING": "cp949:strict", "PYTHONUTF8": "0"}
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            root = Path(folder) / ("작업" + chr(0x1F3E0))
            prepared = run_cli(RENDER_GUARD, "--prepare", "--prompt", "a cabin", "--out-dir", root,
                               "--prefix", "enc", env=cp949)
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            job = Path(json.loads(prepared.stdout)["job_file"])
            done = run_cli(CONNECTOR, "--run", "--job", job, "--comfy-url", mock.base, "--steps", 4,
                           "--seed", 1, env=cp949)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertTrue(Path(json.loads(done.stdout)["raw_output"]).is_file())
        offline = run_cli(CONNECTOR, "--check", "--comfy-url", "http://127.0.0.1:9", env=cp949)
        self.assertEqual(offline.returncode, 3, offline.stdout + offline.stderr)
    def test_offline_gives_exit_3_and_start_guidance(self) -> None:
        with MockComfy() as mock:
            base = mock.base
        done = run_cli(CONNECTOR, "--check", "--comfy-url", base)
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        payload = json.loads(done.stdout)
        self.assertTrue(payload["offline"])
        self.assertTrue(any("--prepare" in item for item in payload["still_works"]))
        self.assertNotIn("Traceback", done.stderr)

    def test_check_and_run_succeed_against_mock(self) -> None:
        with tempfile.TemporaryDirectory() as folder, MockComfy() as mock:
            checked = run_cli(CONNECTOR, "--check", "--comfy-url", mock.base)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            job = prepare_job(Path(folder))
            done = run_cli(CONNECTOR, "--run", "--job", job, "--comfy-url", mock.base,
                           "--steps", 4, "--seed", 9)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertTrue(Path(json.loads(done.stdout)["raw_output"]).is_file())

    def test_remote_url_and_bad_arguments_fail_cleanly(self) -> None:
        for args in (("--check", "--comfy-url", "http://example.com:8188"),
                     ("--run", "--comfy-url", "http://127.0.0.1:1"),
                     ("--run", "--job", "missing_job.json", "--comfy-url", "http://127.0.0.1:1")):
            with self.subTest(args=args):
                done = run_cli(CONNECTOR, *args)
                self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
                self.assertNotIn("Traceback", done.stderr)


    def test_http_error_and_oversized_response_give_actionable_guidance(self) -> None:
        import io as _io
        import urllib.error as _urlerr
        from unittest import mock as _mock

        client = cc.ComfyClient("http://127.0.0.1:8188")
        err = _urlerr.HTTPError(
            "http://127.0.0.1:8188/prompt",
            500,
            "Internal Server Error",
            hdrs={},
            fp=_io.BytesIO(b'{"error": "bad workflow"}'),
        )
        with (
            _mock.patch.object(client.opener, "open", side_effect=err),
            self.assertRaises(cc.ConnectorError) as caught_http,
        ):
            client._call("POST", "/prompt", body=b"{}")
        http_msg = str(caught_http.exception)
        self.assertIn("HTTP 500", http_msg)
        self.assertIn("request settings", http_msg)
        self.assertIn("server logs", http_msg)
        self.assertNotIn("Start ComfyUI", http_msg)

        class _BigResponse:
            def read(self, n: int = -1) -> bytes:
                return b"x" * (n if n > 0 else 100)

            def __enter__(self) -> object:
                return self

            def __exit__(self, *args: object) -> None:
                return None

        with (
            _mock.patch.object(client.opener, "open", return_value=_BigResponse()),
            self.assertRaises(cc.ConnectorError) as caught_big,
        ):
            client._call("GET", "/view", limit=16)
        big_msg = str(caught_big.exception)
        self.assertIn("16 bytes", big_msg)
        self.assertIn("job size", big_msg)
        self.assertIn("output", big_msg)

if __name__ == "__main__":
    unittest.main()
