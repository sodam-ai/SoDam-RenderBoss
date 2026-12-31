// SoDam RenderBoss - UserPromptSubmit hint hook.
// Adds ONE short hint line when the prompt looks like architectural image work, or a shimmering building video.
// It never blocks, never writes files, never starts programs, never uses the network, and always exits 0.
import { realpathSync } from "node:fs";
import { dirname, resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const MAX_SCAN = 3000; // only the beginning of a prompt is examined
const MAX_STDIN = 8 * 1024 * 1024;

const LATIN = (word) => `(?<![A-Za-z0-9])${word}(?![A-Za-z0-9])`;

// Other tools own these: no picture hint (a shimmering building video is judged on its own, below).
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

// A real-photo request stays picture work when the picture goes into a video LATER. Only then these words are taken
// out before EXCLUDED is tested: the request has to say real photo (REALISM) and name no video work (VIDEO_WORK).
const VIDEO_LATER = new RegExp(
  [
    "(?:동영상|영상|비디오)\\s*(?:에(?:다가?)?|용(?:으로)?)?\\s*(?:넣을|쓸|쓰려|사용할|활용할|들어갈|(?:넣기|쓰기|사용하기)\\s*전)",
    "나중에\\s*(?:동영상|영상|비디오)\\s*(?:에(?:다가?)?|용(?:으로)?)\\s*(?:넣|쓰|써|사용|활용)",
    "(?:동영상|영상|비디오)용\\s*(?=(?:[가-힣]+\\s+){0,3}?[가-힣]{0,4}(?:이미지|사진|그림|렌더|스틸))",
    "\\b(?:in|into|for)\\s+(?:a|the|my|our)\\s+video\\s+later\\b",
    "\\blater\\s+(?:[a-z']+\\s+){0,3}?(?:in|into|for)\\s+(?:a|the|my|our)\\s+video\\b",
  ].join("|"),
  "gi",
);
const VIDEO_WORK = new RegExp(
  [
    "자막", "편집", "쇼츠", "숏츠", "숏폼", "릴스", "나레이션", "내레이션", "더빙", "인트로", "아웃트로",
    "애니메이션", "타임랩스", "클립", "초\\s*짜리",
    LATIN("subtitles?"), LATIN("captions?"), LATIN("edit(?:s|ed|ing)?"), LATIN("shorts"), LATIN("reels?"),
    LATIN("narration"), LATIN("voice[\\s-]?over"), LATIN("intro"), LATIN("outro"),
    LATIN("animat(?:e|ed|es|ion|ions)"), LATIN("time[\\s-]?lapse"), LATIN("clips?"),
  ].join("|"),
  "i",
);

// "Make it look like a real photo" next to a room or a building is picture work even without a building-domain word.
// "실사" alone can also mean an on-site inspection, so it counts only in the picture forms.
const REALISM = new RegExp(
  [
    "실사\\s*(?:화|처럼|같이|같은|같게|풍|느낌|이미지|사진|렌더)",
    "실사로\\s*(?:바꿔|바꾸|바꿀|만들|만드|뽑|해|렌더|변환|보이)",
    "(?:실제|진짜)(?:로)?\\s*(?:(?:찍은\\s*)?사진|찍은\\s*(?:것|거))\\s*(?:처럼|같이|같은|같게|느낌)",
    "실물\\s*(?:처럼|같이|같은|같게|느낌)",
    "사진\\s*(?:처럼|같이|같게)",
    "포토\\s*리얼",
    LATIN("photo[\\s-]?real(?:istic(?:ally)?|ism)?"),
    "\\b(?:looks?\\s+)?like\\s+(?:a\\s+)?real\\s+photo",
    "\\blooks?\\s+like\\s+a\\s+photo",
    "\\blooks?\\s+(?:more\\s+)?realistic\\b",
  ].join("|"),
  "i",
);
const ROOM = new RegExp(
  [
    "거실", "침실", "안방", "원룸", "아이\\s*방", "공부방", "작은\\s*방", "(?<![가-힣])방(?=\\s*(?:사진|이미지|그림|렌더))",
    "주방", "부엌", "욕실", "화장실", "서재", "현관", "베란다", "발코니", "로비", "복도", "계단", "회의실", "사무실", "매장",
    "카페", "식당", "객실", "라운지", "아파트", "주택", "빌딩", "실내",
    LATIN("(?:living|dining|bed|bath|meeting)[\\s-]?rooms?"), LATIN("kitchen"), LATIN("lobby"), LATIN("hallway"),
    LATIN("office"), LATIN("apartment"), LATIN("(?<!in-)house"), LATIN("interior"), LATIN("exterior"),
  ].join("|"),
  "i",
);
// Food, pet and people photos taken in such a place are not building work.
const OTHER_SUBJECT = new RegExp(
  [
    "(?:음식|요리|메뉴|음료|케이크|강아지|고양이|반려\\s*(?:동물|견|묘)|인물|얼굴|셀카|프로필|증명|가족|아기)\\s*(?:의\\s*)?(?:사진|이미지|그림|보정)",
    "(?:피부|얼굴)\\s*보정",
    "\\b(?:food|dish|drink|pet|dog|cat|portrait|selfie|profile|face)\\s+(?:photo|picture|image|shot)s?\\b",
    "\\b(?:photo|picture|image|portrait)s?\\s+of\\s+(?:(?:my|a|an|the|our)\\s+)?(?:food|dish|drink|pet|dog|cat|baby|family|face)\\b",
  ].join("|"),
  "i",
);

// Visual edit targets / verbs, used only with building words that have no picture word.
const VISUAL_VERB = /바꿔|바꾸|바꿀|수정|편집|고쳐|변경|만들|생성|그려|그리|합성|뽑아|\b(?:change|edit|make|generate|modify)\b/i;
const VISUAL_TARGET = /조명|석양|노을|야경|재질|마감|질감|색상|하늘|날씨|스타일|분위기|밝기|sunset|lighting|material|texture|sky/i;
const AI_WORD = /(?<![A-Za-z])AI(?![A-Za-z])|인공지능/;

// A shimmering or flickering BUILDING video is this plugin's work (the renderboss-video skill), although other video
// work is not. A request needs all three: a video, a building, and the complaint (or "one photo for a still cut").
const VIDEO = new RegExp(
  [
    "영상", "동영상", "비디오", "애니메이션", "타임랩스", "워크스루", "(?:정지|멈춘|고정)\\s*컷", "(?<![가-힣])[컷샷]",
    "\\.(?:mp4|mov|m4v|avi|mkv|webm)(?![A-Za-z0-9])", LATIN("videos?"), LATIN("footage"), LATIN("clips?"),
    LATIN("shots?"), LATIN("animations?"), LATIN("walk[\\s-]?through"), LATIN("fly[\\s-]?through"),
    LATIN("time[\\s-]?lapse"), LATIN("mp4"),
  ].join("|"),
  "i",
);
const SHIMMER = new RegExp(
  [
    "지글", "자글", "아른거", "어른거", "플리커",
    "깜[빡박](?!\\s*(?:했|해서|하고|해\\s*버|잊))", // not "깜빡했어" (forgot)
    "(?<!손\\s{0,2})떨(?:림|려|리|린|렸)", // not 손떨림 (camera shake)
    LATIN("shimmer(?:s|ed|ing)?"), LATIN("flicker(?:s|ed|ing|y)?"), LATIN("jitter(?:s|ed|ing|y)?"),
    LATIN("strob(?:es|ing)"),
  ].join("|"),
  "i",
);
// "Make a video of this still cut from one photo" is the same work without a complaint.
const STILL_CUT = new RegExp(
  [
    "(?:멈춘|멈춰\\s*있는|정지(?:한|된)?|고정(?:된)?)\\s*(?:카메라\\s*)?(?:컷|장면|샷)",
    "카메라(?:가|는)?\\s*(?:멈춘|멈춰|고정|정지)",
    "\\b(?:still|static|locked[\\s-]?off)(?:[\\s-]camera)?\\s+(?:shot|cut|scene)s?\\b",
    "\\bcamera\\s+(?:is\\s+)?(?:still|static|not\\s+moving)\\b",
  ].join("|"),
  "i",
);
const ONE_PHOTO = new RegExp(
  [
    "정지\\s*사진(?:으로|을\\s*써)", "사진\\s*(?:한|1)\\s*장(?:으로|만으로)",
    "\\b(?:from|with|into|to|use)\\s+(?:a\\s+|one\\s+|the\\s+)?(?:single\\s+)?still\\s+(?:photo|image)\\b",
    "\\b(?:from|with|use)\\s+(?:a\\s+single|one|1)\\s+(?:photo|image)\\b",
  ].join("|"),
  "i",
);
// Building words a video request uses besides DOMAIN and BUILDING: kinds of buildings and their fine textures.
const STRUCTURE = new RegExp(
  [
    "벽돌", "타일", "창살", "창틀", "기와", "외벽", "난간", "루버", "지붕", "한옥", "사옥", "성당", "교회", "박물관", "전시관",
    "도서관", "상가", "모델\\s*하우스", "호텔", "리조트", "펜션", "타워",
    LATIN("museums?"), LATIN("hotels?"), LATIN("church(?:es)?"), LATIN("cathedral"), LATIN("pavilion"), LATIN("villas?"),
    LATIN("brick(?:s|work)?"), LATIN("(?<!video\\s)tiles?"), LATIN("window\\s+(?:bars?|frames?)"),
    LATIN("louvers?"), LATIN("masonry"), LATIN("roof(?:s|ing)?"), LATIN("buildings?(?!\\s+(?:a|an|the|my|our|this)\\s)"),
  ].join("|"),
  "i",
);
// Videos about something else, screens and code, lights that are meant to blink, new video and tool settings.
const NOT_BUILDING_VIDEO = new RegExp(
  [
    "게임", "강의", "수업", "가족", "아기", "강아지", "고양이", "반려", "결혼식", "돌잔치", "여행", "브이로그", "웹캠",
    "화면\\s*녹화", "녹화\\s*화면",
    LATIN("games?"), LATIN("gaming"), LATIN("lecture"), LATIN("family"), LATIN("baby"), LATIN("pet"), LATIN("wedding"),
    LATIN("vlog"), LATIN("webcam"), LATIN("screen[\\s-]?record(?:ing)?s?"),
    "코드", "버그", "컴포넌트", "함수", "플레이어", "홈페이지", "웹\\s*사이트", "웹\\s*페이지", "브라우저", "(?<![가-힣])앱",
    "(?:모니터|디스플레이|프로그램)(?:이|가|에서|은|는)?\\s*(?:자꾸\\s*)?깜[빡박]", LATIN("(?:screen|monitor|display)\\s+(?:is\\s+)?flicker(?:s|ing)?"),
    "CCTV", "버튼", "통화", "회의\\s*녹화", "형광등", "프롬프트", LATIN("video[\\s-]?calls?"), LATIN("prompts?"),
    "설레", "긴장", "가슴", "심장", "목소리", // trembling people, not pictures
    LATIN("css"), LATIN("html"), LATIN("javascript"), LATIN("react"), LATIN("code"), LATIN("bug"), LATIN("component"),
    LATIN("player"), LATIN("website"), LATIN("web\\s*page"), LATIN("browser"), LATIN("led"), LATIN("ui"),
    "깜[빡박](?:이게|거리게|이도록|거리도록)", "(?:깜[빡박](?:이는|거리는))\\s*(?:네온|조명|불빛|전등|촛불|간판|별)",
    LATIN("flickering\\s+(?:neon|lights?|lamps?|candles?|signs?|fire)"),
    "\\bmake\\s+(?:the|a|an)\\s+(?:[a-z-]+\\s+){0,3}?(?:light|sign|lamp|candle|neon)s?\\s+flicker",
    "(?:영상|동영상|비디오)(?:을|를)?\\s*(?:하나\\s*)?(?:새로\\s*)?생성해\\s*(?:줘|주세요|달라)",
    "^\\s*(?:please\\s+)?generate\\b[\\s\\S]{0,60}?\\bvideo\\b",
    "도면", "스케치업", "블렌더", "레빗", LATIN("cad"), LATIN("bim"), LATIN("dwg"), LATIN("dxf"), LATIN("revit"),
    LATIN("rhino"), LATIN("sketchup"), LATIN("blender"),
  ].join("|"),
  "i",
);
// A room alone says little: footage someone shot in a cafe is not a building video.
const SHOT_THERE = /에서\s*(?:찍은|촬영한)|\b(?:shot|filmed|recorded)\s+(?:in|at)\b/i;

export function looksLikeArchitecturalVideoShimmer(text) {
  const head = text.slice(0, MAX_SCAN).replace(VIDEO_LATER, " "); // a picture for a later video is picture work
  if (!VIDEO.test(head)) return false;
  if (!SHIMMER.test(head) && !(STILL_CUT.test(head) && ONE_PHOTO.test(head))) return false;
  if (NOT_BUILDING_VIDEO.test(head)) return false;
  if (COMPOUND.test(head) || DOMAIN.test(head.replace(IT_ARCHITECTURE, " "))) return true;
  if (BUILDING.test(head) || STRUCTURE.test(head)) return true;
  return ROOM.test(head) && !SHOT_THERE.test(head);
}

export function looksLikeArchitecturalImageWork(text) {
  const head = text.slice(0, MAX_SCAN);
  const laterUse = REALISM.test(head) && !VIDEO_WORK.test(head);
  if (EXCLUDED.test(laterUse ? head.replace(VIDEO_LATER, " ") : head)) return false;
  if (COMPOUND.test(head)) return true;
  const domain = DOMAIN.test(head.replace(IT_ARCHITECTURE, " "));
  const building = BUILDING.test(head);
  if (domain && AI_WORD.test(head)) return true;
  if ((domain || building) && PICTURE.test(head)) return true;
  if (building && VISUAL_VERB.test(head) && VISUAL_TARGET.test(head)) return true;
  if ((domain || building || ROOM.test(head)) && REALISM.test(head) && !OTHER_SUBJECT.test(head)) return true;
  return false;
}

function buildHint(scriptsDir) {
  return (
    "[RenderBoss] 건축 이미지 생성·편집 작업이라면 sodam-renderboss 절차를 따르세요: " +
    `(1) python "${scriptsDir}${sep}render_guard.py" --prepare ... ` +
    "(2) 그림은 사용자가 고른 도구(Codex·Antigravity·로컬 ComfyUI)가 만듦. 방법은 스킬 폴더의 generators.md. " +
    "시작 전에 사용자에게 한 번 확인하고 동의한 뒤에만(실행을 이미 명확히 승인했으면 다시 묻지 않음) 도구를 새로 실행. " +
    `ComfyUI면 먼저 python "${scriptsDir}${sep}comfy_connector.py" --check 로 확인해 꺼져 있으면(종료코드 3) 자동으로 켜지 말고 안내, ` +
    "켜져 있고 동의했으면 --run --job <job.json> " +
    "(3) render_guard.py --finalize --job \"<job.json>\" --output \"<받은 그림>\" " +
    "(4) 결과는 renderboss-reviewer로 만든 쪽과 분리해 검수. " +
    "이미지 작업이 아니면 이 안내는 무시하세요. 사용자가 다른 방법을 직접 지시하면 그 지시가 우선이지만, 도구를 지명한 것은 실행 승인이 아니므로 실행 전 확인·동의 규칙은 그대로 적용됩니다."
  );
}

// The video hint: Claude Code writes the instruction sheet and checks; another tool makes the video.
function buildVideoHint(pluginRoot) {
  const skill = resolve(pluginRoot, "skills", "renderboss-video", "SKILL.md");
  return (
    "[RenderBoss] 건축 영상의 떨림·지글거림·깜빡임 점검·고침이면 sodam-renderboss:renderboss-video 절차를 따르세요. " +
    `스킬 설명이 목록에 보이지 않아도 먼저 "${skill}" 파일을 읽고 그대로 따르세요. ` +
    "Claude Code 는 지시서를 쓰고 확인(measure, topaz --check)만 하며, 영상을 만드는 still·topaz 는 직접 실행하지 말고 " +
    "Codex·Antigravity 에 넘깁니다. 만들기(GPU 사용) 전에 대가를 알리고 사용자에게 확인해 동의한 뒤에만 넘깁니다. " +
    "원본은 덮어쓰지 않습니다. 이 작업이 아니면 이 안내는 무시하세요. 사용자가 다른 방법을 직접 지시하면 그 지시가 우선이지만, " +
    "도구를 지명한 것은 실행 승인이 아니므로 확인·동의 규칙은 그대로 적용됩니다."
  );
}

async function readStdin() {
  const chunks = [];
  let size = 0;
  for await (const chunk of process.stdin) {
    size += chunk.length;
    if (size > MAX_STDIN) return null;
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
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

async function main() {
  const raw = await readStdin();
  if (!raw) return;
  let event;
  try {
    event = JSON.parse(raw);
  } catch {
    return;
  }
  if (!event || typeof event !== "object" || typeof event.prompt !== "string") return;

  // Decide from the text first (in memory, instant): prompts that are not this plugin's work never
  // touch the file system, so a slow folder (a network drive, say) cannot delay them.
  const video = looksLikeArchitecturalVideoShimmer(event.prompt);
  if (!video && !looksLikeArchitecturalImageWork(event.prompt)) return;

  const pluginRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  if (typeof event.cwd === "string" && event.cwd && isInsidePluginFolder(event.cwd, pluginRoot)) return;

  const hint = video ? buildVideoHint(pluginRoot) : buildHint(resolve(pluginRoot, "scripts"));
  process.stdout.write(
    JSON.stringify({ hookSpecificOutput: { hookEventName: "UserPromptSubmit", additionalContext: hint } }),
  );
}

// Node loads a module by its real path but keeps the typed one in argv, so through a junction or a symlink the two
// differ and the hook would do nothing. The usual case needs no look at the disk; only otherwise are real paths compared.
function isEntryPoint() {
  try {
    const typed = resolve(process.argv[1]);
    return pathToFileURL(typed).href === import.meta.url
      || realpathSync.native(typed) === realpathSync.native(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
}

// Run only when executed as a hook (importing this file for tests must not read stdin).
if (isEntryPoint()) {
  // If the host stops reading our output (EPIPE), there is nothing to do: the hook still ends with exit code 0.
  process.stdout.on("error", () => {});
  try {
    await main();
  } catch {
    // A hint hook must never disturb the session.
  }
  process.exitCode = 0;
}
