// SoDam RenderBoss (Codex edition) - matching logic of the UserPromptSubmit hint hook.
// Pure functions only: importing this file has no side effects (the entry file does the reading and printing).
import { realpathSync } from "node:fs";
import { resolve, sep } from "node:path";

const MAX_SCAN = 3000; // only the beginning of a prompt is examined

const LATIN = (word) => `(?<![A-Za-z0-9])${word}(?![A-Za-z0-9])`;

// Other tools own these (CAD/BIM/3D/video are out of scope for RenderBoss).
const EXCLUDED = new RegExp(
  [
    "영상", "동영상", "비디오", "도면", "스케치업", "블렌더", "레빗",
    LATIN("video"), LATIN("cad"), LATIN("bim"), LATIN("3d"), LATIN("dwg"), LATIN("dxf"),
    LATIN("revit"), LATIN("rhino"), LATIN("sketchup"), LATIN("blender"),
  ].join("|"),
  "i",
);

// Compounds that already mean "architectural visualization" by themselves.
const COMPOUND = new RegExp(
  ["건축\\s*시각화", "건축\\s*cg", LATIN("archviz"), LATIN("arch\\s*viz"), "architectural\\s+visuali[sz]ation"].join("|"),
  "i",
);

// "software architecture" and the like are IT design, not buildings: they are taken out before DOMAIN is tested.
// Followed by a word for a building, they are part of its name ("Cloud Architecture Center") and stay.
// A missed building request is worse than a hint on an IT one: when unsure, the word stays.
const IT_WORD =
  "(?:software|micro-?services?|system|application|app|database|data|network|security|cloud|server(?:less)?|computer|" +
  "backend|front-?end|web|api|enterprise|solution)";
const BUILDING_NAME =
  "(?:cent(?:er|re)|building(?![\\s-]+blocks?)|museum|hall|house|tower|institute|pavilion|gallery|school|campus|" +
  "headquarters)(?![A-Za-z0-9])";
// "our database" or "my React app". One extra word only before "app": "our timber system" can be part of a building.
const OUR_IT = `(?:our|my)\\s+(?:(?!${BUILDING_NAME})[A-Za-z0-9.+#-]+\\s+(?=app(?:lication)?(?![A-Za-z0-9])))?${IT_WORD}`;
// The clause ends here. A following place or subject ("... in the new museum") is not an end; a comma counts only
// before a request such as ", include a picture".
const CLAUSE_END = "(?=\\s*(?:$|[.;!?]|,\\s*(?:please\\s+)?(?:include|add|make|draw|create|show)(?![A-Za-z])))";
const IT_ARCHITECTURE = new RegExp(
  [
    // "software architecture"
    LATIN(`${IT_WORD}[\\s-]+architect(?:ure|ural)?`) + `(?![\\s-]+${BUILDING_NAME})`,
    // "our software's architecture"
    LATIN(`${OUR_IT}['’]s\\s+architect(?:ure|ural)?(?:[\\s-]+(?:diagram|image|picture))*`) + CLAUSE_END,
    // "the architecture of our software", "an architecture diagram image of our React app"
    LATIN(`architect(?:ure|ural)?(?:[\\s-]+(?:diagram|image|picture))*\\s+of\\s+${OUR_IT}`) + CLAUSE_END,
  ].join("|"),
  "gi",
);

// Building / architecture words. "건설적" means constructive, not construction.
const DOMAIN = new RegExp(
  ["건설(?!적)", "건축", "인테리어", LATIN("architect(?:ure|ural)?"), LATIN("interior\\s+design"), LATIN("construction")].join("|"),
  "i",
);
const BUILDING = new RegExp(
  ["건물", "외관", "파사드", "입면", "투시도", "조감도", LATIN("fa(?:c|ç)ade"), "building\\s+(?:exterior|facade|render)"].join("|"),
  "i",
);

// Picture words (image-specific on purpose: plain "시각화" also means charts).
const PICTURE = new RegExp(
  [
    "이미지", "그림", "사진", "렌더", "투시도", "조감도", "스케치", "일러스트",
    "(?<![A-Za-z])cg(?![A-Za-z])", LATIN("images?"), LATIN("photos?"), LATIN("pictures?"), LATIN("renders?"),
    LATIN("rendering"),
  ].join("|"),
  "i",
);

// Visual edit targets / verbs, used only with building words that have no picture word.
const VISUAL_VERB = /바꿔|바꾸|바꿀|수정|편집|고쳐|변경|만들|생성|그려|그리|합성|뽑아|\b(?:change|edit|make|generate|modify)\b/i;
const VISUAL_TARGET = /조명|석양|노을|야경|재질|마감|질감|색상|하늘|날씨|스타일|분위기|밝기|sunset|lighting|material|texture|sky/i;
const AI_WORD = /(?<![A-Za-z])AI(?![A-Za-z])|인공지능/;

const PROMPT_KEYS = ["prompt", "user_prompt", "userPrompt"];

export function looksLikeArchitecturalImageWork(text) {
  const head = text.slice(0, MAX_SCAN);
  if (EXCLUDED.test(head)) return false;
  if (COMPOUND.test(head)) return true;
  const domain = DOMAIN.test(head.replace(IT_ARCHITECTURE, " "));
  const building = BUILDING.test(head);
  if (domain && AI_WORD.test(head)) return true;
  if ((domain || building) && PICTURE.test(head)) return true;
  if (building && VISUAL_VERB.test(head) && VISUAL_TARGET.test(head)) return true;
  return false;
}

// True when `cwd` is the plugin folder or lies inside it (the plugin is being developed, so no hint is wanted).
// The file system is asked for each folder's real spelling (read-only): that settles upper/lower case on Windows
// without merging folders that differ only by case, and it follows junctions and symlinks.
// If the file system cannot answer (missing folder, no permission), only identical spellings count as the same
// folder: a wrong answer then costs one harmless extra hint line, so there is no guessing about letter case.
export function isInsidePluginFolder(cwd, pluginRoot, realpath = realpathSync.native) {
  let here;
  let root;
  try {
    here = realpath(resolve(cwd));
    root = realpath(resolve(pluginRoot));
  } catch {
    here = resolve(cwd);
    root = resolve(pluginRoot);
  }
  return here === root || here.startsWith(root + sep);
}

// The hint is an instruction too: a session may act on it alone, so it carries the skill's safety order.
// The skill file is named by path because Codex can leave a skill out of its list when there are too many.
export function buildHint(pluginRoot) {
  const skill = resolve(pluginRoot, "skills", "architectural-render-guard", "SKILL.md");
  const script = resolve(pluginRoot, "scripts", "render_guard.py");
  return (
    "[RenderBoss] 건축 이미지 생성·편집 작업이면 architectural-render-guard 절차를 따르세요. " +
    `스킬 목록에 보이지 않아도 먼저 "${skill}" 파일을 읽고 그대로 따르세요. ` +
    `(1) python "${script}" --prepare ... 로 시작 ` +
    "(2) 그림은 Codex 내장 image_gen 으로 만들되, 시작 전에 사용자에게 한 번 확인하고 동의한 뒤에만 생성(생성 실행을 이미 명확히 승인했으면 다시 묻지 않음) " +
    '(3) 원본 파일은 덮어쓰지 말고 --finalize --job "<job.json>" --output "<받은 그림>" 으로 새 파일에 저장 ' +
    "(4) 결과는 만든 쪽과 분리해 원본과 대조 검수(건물 형태·층수·출입구·창·간판 글자 보존). " +
    "이미지 작업이 아니면 이 안내는 무시하세요. 사용자가 다른 방법을 직접 지시하면 그 지시가 우선이지만, 도구를 지명한 것은 실행 승인이 아니므로 실행 전 확인·동의 규칙은 그대로 적용됩니다."
  );
}

// Returns the hint text for one hook event, or null when nothing should be added.
// Prompts that are not about architectural images are decided from the text alone (in memory, instant): they never
// touch the file system, so a slow folder (a network drive, say) cannot delay them.
export function hintFor(event, pluginRoot) {
  if (!event || typeof event !== "object") return null;
  const name = event.hook_event_name ?? event.hookEventName;
  if (name !== undefined && name !== "UserPromptSubmit") return null;
  const key = PROMPT_KEYS.find((candidate) => typeof event[candidate] === "string");
  if (key === undefined) return null;
  if (!looksLikeArchitecturalImageWork(event[key])) return null;
  if (typeof event.cwd === "string" && event.cwd && isInsidePluginFolder(event.cwd, pluginRoot)) return null;
  return buildHint(pluginRoot);
}
