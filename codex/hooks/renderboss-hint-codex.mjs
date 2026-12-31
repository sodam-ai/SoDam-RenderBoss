// SoDam RenderBoss (Codex edition) - UserPromptSubmit hint hook.
// Adds ONE short hint line when the prompt looks like architectural image work, or a shimmering building video.
// It never blocks, never writes files, never starts programs, never uses the network, and always exits 0.
// Codex starts it with `node -e "import(...)"` on Windows, so it runs as soon as it is loaded (no argv check).
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { hintFor } from "./renderboss-hint-core.mjs";

const MAX_STDIN = 8 * 1024 * 1024;

async function readStdin() {
  if (process.stdin.isTTY) return null; // started by hand with no input: nothing to read
  const chunks = [];
  let size = 0;
  for await (const chunk of process.stdin) {
    size += chunk.length;
    if (size > MAX_STDIN) return null;
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
}

async function main() {
  const raw = await readStdin();
  if (!raw) return;
  let event;
  try {
    event = JSON.parse(raw);
  } catch {
    return;
  }
  const pluginRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const hint = hintFor(event, pluginRoot);
  if (!hint) return;
  process.stdout.write(
    JSON.stringify({ continue: true, hookSpecificOutput: { hookEventName: "UserPromptSubmit", additionalContext: hint } }),
  );
}

// If the host stops reading our output (EPIPE), there is nothing to do: the hook still ends with exit code 0.
process.stdout.on("error", () => {});
try {
  await main();
} catch {
  // A hint hook must never disturb the session.
}
process.exitCode = 0;
