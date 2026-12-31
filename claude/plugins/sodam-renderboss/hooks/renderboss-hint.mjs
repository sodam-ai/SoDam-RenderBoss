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
// work is not. The hint needs positive evidence, and silence is the answer when in doubt: an existing video, a
// building, and either the complaint REPORTED or a FIX asked of it. A word that only describes ("창살이 깜빡이는 영상",
// a file name to save as) is not evidence. A request for a new video, or one that refuses the fix, is silent.
const VIDEO = new RegExp(
  [
    "영상", "동영상", "비디오", "애니메이션", "타임랩스", "워크스루", "(?:정지|멈춘|고정)\\s*컷", "(?<![가-힣])[컷샷]",
    "\\.(?:mp4|mov|m4v|avi|mkv|webm)(?![A-Za-z0-9])", LATIN("videos?"), LATIN("footage"), LATIN("clips?"),
    LATIN("shots?"), LATIN("animations?"), LATIN("walk[\\s-]?through"), LATIN("fly[\\s-]?through"),
    LATIN("time[\\s-]?lapse"), LATIN("mp4"),
  ].join("|"),
  "i",
);

// The complaint said of something that is there now: "지글거려", "깜빡이는데", "떨림이 있어". Not "깜빡이는 영상".
const COMPLAINT_NOUN =
  "(?:지글거림|자글거림|지글지글|깜[빡박](?:임|거림)|깜빡깜빡|(?<!손\\s{0,2})떨림|아른거림|어른거림|플리커)"; // not 손떨림
const KO_THING = "(?:것|거|게|걸|건)(?=$|[^가-힣]|이|은|는|도|을|를|야|지|같)"; // not 건물, 거실, 게임
const KO_SAID = `(?:는데|던데|더라|더니|길래|니까|거든|잖|고\\s*있|는지|는구나|는군|는\\s*(?:듯|${KO_THING}|현상|문제|이유|증상|중))`;
const KO_NOT_DESCRIBING = "(?!야|\\s*보이(?:는|던|게))"; // not "깜빡여야 해", "지글거려 보이는 영상"
const KO_STATED = new RegExp(
  [
    `(?:지글|자글|아른|어른|깜[빡박])거(?:려${KO_NOT_DESCRIBING}|린다|린대|립니다|리네|렸|리${KO_SAID})`,
    `깜[빡박](?:여${KO_NOT_DESCRIBING}|인다|입니다|이네|였|이${KO_SAID})`,
    `(?<!손\\s{0,2})떨(?:려${KO_NOT_DESCRIBING}|린다|립니다|리네|렸|리${KO_SAID})`,
    "(?:깜빡깜빡|지글지글|자글자글)(?:(?=\\s*(?:$|[.!?~]))|\\s*(?:해(?!야)|한다|합니다|하네|하는데|거려|댄다|대는데))",
    `${COMPLAINT_NOUN}(?:\\s*(?:현상|증상))?(?:이|가|도|은|는)?\\s*(?:(?:좀|자꾸|계속|너무|심하게)\\s*)?` +
      `(?:있(?:어|음|네|다|습|는데|더|고|나|니|냐|지|는\\s*(?:듯|${KO_THING}))|심(?:해|하다|하네|한데|함|합)|보여|보인다|보입|보임|생겨|생겼|생긴다|생깁|생기네|생기는데|` +
      "나타[나났난]|발생|거슬)",
  ].join("|"),
  "i",
);
const EN_STATED = new RegExp(
  [
    "\\b(?:shimmers|flickers|jitters|strobes|shimmered|flickered|jittered)\\b",
    "\\b(?:bricks|tiles|windows|walls|frames|bars|louvers|roofs|lines|edges|textures)\\s+(?:shimmer|flicker|jitter)\\b",
    "\\b(?:is|are|was|were|been|keeps?|kept|starts?|started|still|looks|seems|it['’]s)\\s+(?:(?:really|very|so|too|badly|a\\s+bit)\\s+)?" +
      "(?:shimmering|flickering|jittering|jittery|strobing|shimmery|flickery)\\b",
    "\\b(?:there(?:\\s+is|\\s+are|['’]s)|has|have|having|getting|seeing|see|notic(?:e|ed|ing))\\s+" +
      "(?:(?!no\\b|not\\b)[a-z-]+\\s+){0,2}?(?:(?:shimmer|flicker|jitter)\\b|" +
      "(?:shimmering|flickering)(?=\\s*(?:$|[.!?,]|(?:in|on|at|when|along|around)\\b)))",
    "\\b(?:shimmer(?:ing)?|flicker(?:ing)?|jitter)\\s+(?:problem|issue|artifacts?)\\b",
    "\\b(?:is|are)\\s+(?:the|this|that|these|my|our)\\s+(?:[a-z']+\\s+){0,3}?(?:shimmering|flickering|jittering|jittery)" +
      "(?=\\s*(?:$|\\?|(?:again|on|in)\\b))",
    "\\b(?:shimmer|flicker|jitter)\\b[^.!?\\n]{0,40}?\\bneeds?\\s+(?:fixing|to\\s+be\\s+fixed)\\b",
    "\\bsomething\\s+about\\s+(?:the|this)\\s+(?:shimmer|flicker|jitter)",
    "\\bcheck(?:ed|ing)?\\s+(?:[a-z']+\\s+){0,4}?for\\s+(?:shimmer|flicker|jitter)",
    "\\bwhy\\s+(?:does|do|is|are)\\b[^.!?\\n]{0,40}?(?:shimmer|flicker|jitter)",
  ].join("|"),
  "i",
);
// In English the same verb can describe a video that is wanted: "create a video of a facade that shimmers".
const EN_CLAUSE = /[.!?](?=\s|$)|[\n;,]|\b(?:and|but|then|because)\b/i;
const EN_RELATIVE = /\b(?:that|which)\s+(?:(?:is|are|also|always|softly|gently)\s+)?$/i;

function statesProblem(head) {
  if (KO_STATED.test(head)) return true;
  return head.split(EN_CLAUSE).some((part) => {
    const said = part.match(EN_STATED);
    if (said === null) return false;
    const before = part.slice(0, said.index);
    return !EN_RELATIVE.test(before);
  });
}

// A fix or a check asked of the complaint itself: "지글거림 잡아줘", "자글거리는 영상 고쳐줘", "fix the brick shimmer".
const FIX_OF_COMPLAINT = new RegExp(
  [
    `${COMPLAINT_NOUN}(?:\\s*현상)?(?:이|가|도|을|를|은|는|만|부터|이랑|까지)?\\s*` +
      "(?:(?:있(?:는지|나)|없(?:는지|나)|여부(?:를)?)\\s*)?(?:(?:좀|먼저|같이|함께|한번)\\s*)?" +
      "(?:점검|확인|검사|측정|고쳐|고치|고칠|수정|개선|완화|안정화|처리해|없애|줄여|줄이|잡아|잡고|제거|해결|보정|손봐|" +
      "봐\\s*[줘주]|(?:없게|안\\s*(?:나게|생기게))\\s*(?:좀\\s*)?(?:해\\s*[줘주달]|고쳐))",
    "(?:거리는|깜[빡박]이는|떨리는)\\s+(?:[가-힣A-Za-z0-9._-]+\\s+){0,3}?" +
      "(?:영상|동영상|비디오|애니메이션|타임랩스|워크스루|컷|장면|[A-Za-z0-9_-]+\\.(?:mp4|mov)|벽돌|타일|창살|창틀|기와|외벽|지붕|난간|무늬|부분)" +
      "(?:을|를|은|는|도)?\\s*(?:(?:좀|한번|먼저)\\s*)?" +
      "(?:고쳐|고치|수정|점검|확인|잡아|손봐|없애|줄여|봐\\s*줘|다시\\s*(?:좀\\s*)?(?:만들어|뽑아|생성해|렌더해))",
    "(?:(?:지글|자글|아른|어른|깜[빡박])거리|깜[빡박]이|떨리)지\\s*않게\\s*(?:좀\\s*)?(?:해|고쳐|바꿔|손봐|잡아)",
    "(?<![가-힣])안\\s*(?:(?:지글|자글|깜[빡박])거리|깜[빡박]이|떨리)게\\s*(?:좀\\s*)?(?:해|고쳐|바꿔|손봐|잡아)",
    "\\b(?:fix|check|reduce|remove|stop|clean\\s+up|get\\s+rid\\s+of|stabili[sz]e|correct|solve|repair|inspect|measure|eliminate|minimi[sz]e|smooth\\s+out)(?:s|es|ed|ing)?\\s+(?:(?:the|this|that|its|any|our|my)\\s+)?(?:(?!subtitles?\\b|captions?\\b|typos?\\b|monitor\\b|display\\b)[a-z]+\\s+){0,2}?(?:shimmer|flicker|jitter|strob)",
  ].join("|"),
  "i",
);
// "건물 영상 떨림. 고쳐줘", "… has tiles that flicker, fix it": the complaint is named and the fix asked right after.
const NAMED_COMPLAINT = new RegExp(
  `${COMPLAINT_NOUN}|(?:지글|자글|아른|어른|깜[빡박])거리는|깜[빡박]이는|(?<!손\\s{0,2})떨리는`,
);
const BARE_FIX =
  /[.!?\n,]\s*(?:(?:이거|그거|영상(?:을|도)?)\s*)?(?:(?:좀|한번)\s*)?(?:점검해|고쳐|없애|줄여|잡아|해결해|손봐)/;
const EN_NAMED = /(?<![A-Za-z])(?:shimmer|flicker|jitter|strob)/i;
const EN_FIX_IT = /\b(?:fix|stabili[sz]e|repair)\s+(?:(?:it|them)\b|(?:this|that)(?=\s*(?:$|[.!?,])))/i;

function asksForTheFix(head) {
  if (FIX_OF_COMPLAINT.test(head)) return true;
  if (NAMED_COMPLAINT.test(head) && BARE_FIX.test(head)) return true;
  return EN_NAMED.test(head) && EN_FIX_IT.test(head);
}

// A new video that is asked for or directed is the video maker's work, whatever else the sentence says.
const NEW_VIDEO_ASKED = new RegExp(
  [
    "(?<![가-힣])새(?:로운)?\\s*(?:AI\\s*)?(?:영상|동영상|비디오|애니메이션|타임랩스|워크스루)",
    "(?:영상|동영상|비디오|애니메이션|타임랩스|워크스루)(?:을|를|도|으로|로)?\\s*(?:(?:하나|한\\s*편)\\s*)?" +
      "(?:만들(?:어(?!\\s*(?:진|져|졌|놓|뒀|둔|둘|낸|냈|본|봤|보니|왔|온|준|줬(?!으면)))|고\\s*싶|자|래)|생성해|제작해|뽑아|렌더해)",
    "새로\\s*(?:만들어|뽑아|생성해|제작해|렌더해)",
    "연출해",
    "(?:거리|이)는\\s*(?:게|것이|모습이|느낌이)\\s*(?:잘\\s*)?보이게",
    "(?<!안\\s{0,2})(?:지글거리|깜[빡박]이|깜[빡박]거리)게\\s*(?:해|만들|보이|표현)",
    "\\b(?:create|generate|make|produce|render|want)\\s+(?:me\\s+)?(?:a|an|another|some|one\\s+more)\\s+" +
      "(?:(?!(?:to|for|of|in|on|from|with)\\b)[a-z0-9'-]+\\s+){0,4}?(?:video|animation|clip|walk[\\s-]?through|fly[\\s-]?through|time[\\s-]?lapse)s?\\b",
    "\\b(?:create|generate)\\s+(?:new\\s+)?(?:video|animation|clip)s?\\b",
    "\\bnew\\s+(?:ai[\\s-]?)?(?:video|animation|clip|walk[\\s-]?through|fly[\\s-]?through)\\b",
    "\\banimate\\b",
    "\\bmake\\s+(?:sure\\s+(?:that\\s+)?)?(?:the\\s+)?(?:neon\\s+)?(?:windows?|lights?|lamps?|signs?)\\s+(?:(?:is|are)\\s+)?(?:flicker|shimmer)",
  ].join("|"),
  "i",
);
// The fix is refused: "줄이지 말고", "고치지 마", "don't remove". "원본은 수정하지 말고" only protects the original.
const FIX_REFUSED = new RegExp(
  [
    "(?<!원본(?:은|는|을|를|도)?\\s{0,2})(?:줄이|고치|없애|잡|수정하|제거하|보정하|점검하|완화하)지\\s*(?:는\\s*)?" +
      "(?:마(?![가-힣])|마요|마세요|마라|말고|말아|말라|않아도)",
    "\\b(?:do\\s*n[o'’]?t|do\\s+not|never|no\\s+need\\s+to)\\s+(?:try\\s+to\\s+)?" +
      "(?:fix|reduce|remove|stop|stabili[sz]e|repair|correct)\\b(?!\\s+(?:the\\s+)?original)",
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
// Videos about something else, screens and code, and effects that are asked for.
const NOT_BUILDING_VIDEO = new RegExp(
  [
    "게임", "강의", "수업", "가족", "아기", "강아지", "고양이", "반려", "결혼식", "돌잔치", "여행", "브이로그", "웹캠",
    "화면\\s*녹화", "녹화\\s*화면",
    LATIN("games?"), LATIN("gaming"), LATIN("lecture"), LATIN("family"), LATIN("baby"), LATIN("pet"), LATIN("wedding"),
    LATIN("vlog"), LATIN("webcam"), LATIN("screen[\\s-]?record(?:ing)?s?"),
    "코드", "버그", "컴포넌트", "함수", "플레이어", "홈페이지", "웹\\s*사이트", "웹\\s*페이지", "브라우저", "(?<![가-힣])앱",
    "(?:모니터|디스플레이|프로그램)(?:이|가|에서|은|는)?\\s*(?:자꾸\\s*)?깜[빡박]", LATIN("(?:screen|monitor|display)\\s+(?:is\\s+)?flicker(?:s|ing)?"),
    "CCTV", "버튼", "통화", "회의\\s*녹화", "형광등", LATIN("video[\\s-]?calls?"),
    "설레", "긴장", "가슴", "심장", "목소리", // trembling people, not pictures
    LATIN("css"), LATIN("html"), LATIN("javascript"), LATIN("react"), LATIN("code"), LATIN("bug"), LATIN("component"),
    LATIN("player"), LATIN("website"), LATIN("web\\s*page"), LATIN("browser"), LATIN("led"), LATIN("ui"),
    "\\b(?:shimmer(?:ing)?|flicker(?:ing)?|strob(?:e|ing)|jitter)\\s+effects?\\b", "(?:깜[빡박]|지글거|떨림)[가-힣]{0,3}\\s*효과",
  ].join("|"),
  "i",
);
// The user says the video itself is fine: the trouble is somewhere else. "정상적으로 열리는데" says no such thing,
// and a fix that is asked for wins.
const VIDEO_IS_FINE = new RegExp(
  [
    "(?:영상|파일|mp4)(?:\\s*파일)?(?:에는|엔|은|는|에|이|가)?\\s*(?:아무\\s*)?" +
      "(?:문제(?:가|는)?\\s*(?:전혀\\s*)?없(?!이)|이상(?:이|은)?\\s*없(?!이)|멀쩡(?!히|하게)|정상(?!적|으로))",
    "\\b(?:video|clip|footage|file)(?:\\s+file|\\s+itself)?\\s+(?:is|looks|plays)\\s+(?:fine|ok(?:ay)?|clean|normal)\\b",
    "\\bnothing\\s+(?:is\\s+)?wrong\\s+with\\s+the\\s+(?:video|clip|footage|file)\\b",
  ].join("|"),
  "i",
);
// A modelling tool named as the SOURCE of an existing video is fine; work inside the tool belongs to another tool.
const TOOL = "(?:블렌더|스케치업|레빗|라이노|(?<![A-Za-z])(?:blender|sketchup|revit|rhino)(?![A-Za-z]))";
const TOOL_SOURCE = new RegExp(
  [
    `${TOOL}(?:에서|으로|로)\\s*(?:[가-힣]+\\s+)?(?:렌더(?:링)?\\s*(?:한|했던)|뽑은|만든|출력한|내보낸|작업한)`,
    `${TOOL}\\s*(?:렌더(?:링)?\\s*)?(?=영상|동영상|비디오|애니메이션)`,
    "(?:rendered|exported|made|created)\\s+(?:in|from|with|by|out\\s+of)\\s+(?:blender|sketchup|revit|rhino)(?![A-Za-z])",
    LATIN("(?:blender|sketchup|revit|rhino)[\\s-](?:rendered|made)"),
    LATIN("(?:blender|sketchup|revit|rhino)(?=\\s+(?:video|footage|clip|animation)(?![A-Za-z]))"),
  ].join("|"),
  "gi",
);
const TOOL_WORK = new RegExp(
  [
    "도면", "스케치업", "블렌더", "레빗", "라이노", LATIN("cad"), LATIN("bim"), LATIN("dwg"), LATIN("dxf"), LATIN("revit"),
    LATIN("rhino"), LATIN("sketchup"), LATIN("blender"),
  ].join("|"),
  "i",
);
const TOOL_SETTINGS = /렌더(?:링)?\s*설정|샘플\s*수|애드온|render\s+settings?|add-?on/i;

// The request is about another job (subtitles, music, cutting…) or another target (the monitor and its settings).
// Then a reported shimmer is only a description, unless the user also asks to fix it.
const OTHER_JOB = new RegExp(
  [
    "자막", "음악", "효과음", "나레이션", "내레이션", "더빙", "인트로", "아웃트로", "제목", "타이틀", "썸네일", "로고",
    "워터마크", "글자", "글씨", "폰트", "오타", "색감", "색상", "색\\s*보정", "밝기", "음량", "소리", "속도", "용량", "압축",
    "인코딩", "업로드", "자르", "잘라", "트림", "이어\\s*붙", "합쳐",
    LATIN("bgm"), LATIN("subtitles?"), LATIN("captions?"), LATIN("music"), LATIN("audio"), LATIN("sound"),
    LATIN("narration"), LATIN("voice[\\s-]?over"), LATIN("intro"), LATIN("outro"), LATIN("title"), LATIN("thumbnail"),
    LATIN("logo"), LATIN("watermark"), LATIN("font"), LATIN("typos?"), LATIN("colou?r(?:\\s+grad(?:e|ing))?"),
    LATIN("brightness"), LATIN("volume"), LATIN("speed"), LATIN("trim"), LATIN("crop"), LATIN("upload"), LATIN("compress"),
  ].join("|"),
  "i",
);
const DEVICE_SETUP = new RegExp(
  [
    "(?:모니터|디스플레이|프로젝터|텔레비전|티비|(?<![A-Za-z])TV(?![A-Za-z]))[^.!?\\n]{0,12}?(?:설정|주사율|드라이버|케이블|때문)",
    "주사율", "\\brefresh\\s*rate\\b", "\\b(?:monitor|display|screen|projector|tv)\\s+(?:settings?|driver|cable)\\b",
  ].join("|"),
  "i",
);
const DEVICE_WORD = /모니터|디스플레이|프로젝터|주사율|설정|\b(?:monitor|display|projector|screen|settings?)\b/i;
// Another job only mentioned, not asked: done later ("자막 넣기 전에") or fine as it is ("소리는 괜찮아").
const JOB_ASIDE = new RegExp(
  [
    "(?:자막|음악|편집|업로드)[^.!?\\n,]{0,10}?전에", "\\bbefore\\s+(?:adding|editing|uploading)\\b[^.!?,\\n]{0,25}",
    "(?:자막|음악|소리|색감|밝기)(?:은|는|도)?\\s*(?:괜찮|그대로|멀쩡|문제\\s*없)",
    "\\b(?:audio|sound|music|captions?|subtitles?)\\s+(?:is|are)\\s+(?:fine|ok(?:ay)?)\\b",
  ].join("|"),
  "gi",
);
const FIX_VERB = /점검|고쳐|고치|고칠|없애|줄여|줄이|잡아|잡고|제거|해결|\b(?:deflicker|fix(?:es|ing)?|check|reduce|remove|stop|stabili[sz]e|repair)\b/i;
const CLAUSE_BREAK = /[.!?\n;,]|(?:인데|는데|지만|면서|며|고)\s|\b(?:and|but|then|also|while)\b/i;

function asksToFix(head) {
  if (asksForTheFix(head)) return true;
  return head.split(CLAUSE_BREAK).some((part) => FIX_VERB.test(part) && !OTHER_JOB.test(part) && !DEVICE_WORD.test(part));
}

// A room alone says little: footage someone shot in a cafe is not a building video.
const SHOT_THERE = /에서\s*(?:찍은|촬영한)|\b(?:shot|filmed|recorded)\s+(?:in|at)\b/i;

export function looksLikeArchitecturalVideoShimmer(text) {
  const head = text.slice(0, MAX_SCAN).replace(VIDEO_LATER, " "); // a picture for a later video is picture work
  if (!VIDEO.test(head)) return false;
  if (NEW_VIDEO_ASKED.test(head) || FIX_REFUSED.test(head)) return false;
  if (!asksForTheFix(head) && !statesProblem(head)) return false;
  if (NOT_BUILDING_VIDEO.test(head)) return false;
  if (TOOL_WORK.test(head.replace(TOOL_SOURCE, " ")) || (TOOL_WORK.test(head) && TOOL_SETTINGS.test(head))) return false;
  const asked = head.replace(JOB_ASIDE, " ");
  if ((OTHER_JOB.test(asked) || DEVICE_SETUP.test(asked) || VIDEO_IS_FINE.test(asked)) && !asksToFix(asked)) return false;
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
