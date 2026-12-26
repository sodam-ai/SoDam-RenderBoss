// SoDam RenderBoss (Antigravity edition) - PreInvocation hint hook.
// Adds ONE short hint line on invocationNum === 0 when the prompt looks like architectural image work.
// Never blocks, never writes files, never starts programs, never uses the network, and always exits 0.
import { readFileSync, statSync } from "node:fs";
import { basename, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { isInsidePluginFolder, looksLikeArchitecturalImageWork } from "./renderboss-hint-core.mjs";

const MAX_STDIN = 8 * 1024 * 1024;
const EMPTY_OUTPUT = "{}";

async function readStdin() {
  if (process.stdin.isTTY) return null;
  const chunks = [];
  let size = 0;
  for await (const chunk of process.stdin) {
    size += chunk.length;
    if (size > MAX_STDIN) return null;
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
}

function resolveWorkspace(event) {
  if (typeof event.cwd === "string" && event.cwd.trim() !== "") {
    return event.cwd;
  }
  if (
    Array.isArray(event.workspacePaths) &&
    event.workspacePaths.length > 0 &&
    typeof event.workspacePaths[0] === "string" &&
    event.workspacePaths[0].trim() !== ""
  ) {
    return event.workspacePaths[0];
  }
  return null;
}

// With a global and a workspace install both present, Antigravity may run both hooks and print two hints.
// Only the global copy steps aside, and only when the workspace copy is this very hook: the same manifest, the same
// registration and the same code, as files of its own. Workspace customizations rank above global ones, so that copy
// runs whether the two are merged or one replaces the other. Anything else (missing, damaged, switched off, another
// version, a link back to this copy) cannot be confirmed to speak, so this copy speaks: two hints are better than none.
const HOOK_FILES = ["plugin.json", "hooks.json", "hooks/renderboss-hint-agy.mjs", "hooks/renderboss-hint-core.mjs"];

function leavesHintToWorkspaceCopy(workspace, pluginRoot) {
  const config = dirname(dirname(pluginRoot));
  const isGlobalCopy =
    basename(dirname(pluginRoot)) === "plugins" && basename(config) === "config" && basename(dirname(config)) === ".gemini";
  if (!isGlobalCopy) return false;
  const copy = resolve(workspace, ".agents", "plugins", "sodam-renderboss");
  try {
    return HOOK_FILES.every((file) => {
      const theirs = resolve(copy, file);
      const ours = readFileSync(resolve(pluginRoot, file));
      const found = statSync(theirs);
      // Only a regular file of the same size is opened: anything else cannot be the same file.
      if (!found.isFile() || found.size !== ours.length) return false;
      return !isInsidePluginFolder(theirs, pluginRoot) && readFileSync(theirs).equals(ours);
    });
  } catch {
    return false;
  }
}

function buildAgyHint(pluginRoot) {
  const skill = resolve(pluginRoot, "skills", "renderboss", "SKILL.md");
  const renderGuard = resolve(pluginRoot, "scripts", "render_guard.py");
  const agyRatio = resolve(pluginRoot, "scripts", "agy_ratio.py");
  return (
    `[RenderBoss] 건축 이미지 생성·편집 작업이면 renderboss 절차를 따르세요. ` +
    `먼저 "${skill}" 파일을 읽고 그대로 따르세요. ` +
    `(1) python "${renderGuard}" --prepare ... 로 시작 ` +
    `(2) 편집이면 python "${agyRatio}" pad 로 지원 비율에 맞춘 뒤 내장 이미지 생성으로 그리되, 시작 전에 사용자에게 한 번 확인하고 동의한 뒤에만 생성(생성 실행을 이미 명확히 승인했으면 다시 묻지 않음) ` +
    `(3) 원본은 덮어쓰지 말고 unpad·check 뒤 --finalize --job "<job.json>" --output "<결과>" 로 새 파일에 저장 ` +
    `(4) 결과는 원본과 대조해 결함부터 점검(건물 형태·층수·출입구·창·간판 글자). ` +
    `이미지 작업이 아니면 이 안내는 무시하세요. ` +
    `사용자가 다른 방법을 직접 지시하면 그 지시가 우선이지만, 도구를 지명한 것은 실행 승인이 아니므로 실행 전 확인·동의 규칙은 그대로 적용됩니다.`
  );
}

function computeOutput(event, pluginRoot) {
  if (!event || typeof event !== "object" || Array.isArray(event)) return EMPTY_OUTPUT;
  if (event.hookEventName !== undefined && event.hookEventName !== "PreInvocation") return EMPTY_OUTPUT;
  if (event.invocationNum !== 0) return EMPTY_OUTPUT;
  if (typeof event.lastUserInput !== "string") return EMPTY_OUTPUT;
  if (!looksLikeArchitecturalImageWork(event.lastUserInput)) return EMPTY_OUTPUT;
  const workspace = resolveWorkspace(event);
  if (workspace !== null && isInsidePluginFolder(workspace, pluginRoot)) return EMPTY_OUTPUT;
  if (workspace !== null && leavesHintToWorkspaceCopy(workspace, pluginRoot)) return EMPTY_OUTPUT;
  const hint = buildAgyHint(pluginRoot);
  return JSON.stringify({
    injectSteps: [{ systemMessage: { systemMessage: hint } }],
    terminationBehavior: "",
  });
}

async function main() {
  const raw = await readStdin();
  if (!raw) {
    process.stdout.write(`${EMPTY_OUTPUT}\n`);
    return;
  }
  let event;
  try {
    event = JSON.parse(raw);
  } catch {
    process.stdout.write(`${EMPTY_OUTPUT}\n`);
    return;
  }
  const pluginRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  process.stdout.write(`${computeOutput(event, pluginRoot)}\n`);
}

process.stdout.on("error", () => {});
try {
  await main();
} catch {
  try {
    process.stdout.write(`${EMPTY_OUTPUT}\n`);
  } catch {
    // 무시: 훅은 항상 종료코드 0으로 끝납니다.
  }
}
process.exitCode = 0;
