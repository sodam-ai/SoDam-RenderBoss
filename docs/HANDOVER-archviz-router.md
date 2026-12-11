# 인계 문서: SoDam-Agent `archviz-router` 표 정정 요청

> 대상: SoDam-Agent(autonomy-team) 담당 세션과 SoDam-TurnKey 담당 세션. **이 저장소(SoDam-RenderBoss)는 그 파일들을 수정하지 않았습니다.** 아래는 정정해 달라는 요청일 뿐이며, 반영 여부와 방식은 담당 세션이 정합니다.
> 작성: 2026-11-20 · 갱신: 2026-12-11(저장소 통합 반영) · 근거: 읽기 전용 확인

## 무엇이 달라졌나

1. **2026-11-20**: Claude Code 용 `sodam-renderboss` 플러그인이 생겼습니다.
2. **2026-12-11**: 세 판이 저장소 `sodam-ai/SoDam-RenderBoss`(공개, Apache-2.0) 하나로 합쳐졌습니다(v0.2.0).

| 판 | 저장소 안 위치 | 이름 | 설치 |
|---|---|---|---|
| Claude Code | 저장소 루트 | 플러그인 `sodam-renderboss` · 스킬 `renderboss` · 서브에이전트 `renderboss-reviewer` | `claude plugin install sodam-renderboss --marketplace sodam-ai/SoDam-RenderBoss` |
| Codex | `codex/` | 플러그인 `architectural-render-guard` · 스킬 `codex/plugins/architectural-render-guard/skills/architectural-render-guard/SKILL.md` | `codex plugin marketplace add https://github.com/sodam-ai/SoDam-RenderBoss.git --ref main` 다음 `codex plugin add architectural-render-guard@architectural-render-guard` |
| Antigravity | `agy/` | 플러그인 `sodam-renderboss` · 스킬 `agy/plugins/sodam-renderboss/skills/renderboss/SKILL.md` | 프로젝트 폴더마다 `python agy/install.py --project <폴더>` |

옛 저장소 `sodam-ai/SoDam-RenderBoss-Codex`는 **보관(Archive)** 됐습니다. 읽기·내려받기는 되지만 더는 고쳐지지 않습니다.

## 고쳐야 할 문구

`plugins/autonomy-team/skills/archviz-router/SKILL.md`가 RenderBoss를 "Codex 전용"으로 적고 있습니다. **판마다 줄 번호가 달라서(예: 27·57행, 31·61행, 33·63행) 줄 번호 대신 `SoDam-RenderBoss-Codex`로 검색하세요.**

| 찾을 문구(요지) | 지금 맞지 않는 이유 |
|---|---|
| 건축 렌더 이미지 생성 → `SoDam-RenderBoss-Codex` / `skills/architectural-render-guard/SKILL.md` / "다른 호스트(Codex) 전용 플러그인 형식" | Claude Code판·Antigravity판이 있고, Codex판의 저장소와 경로가 바뀌었습니다 |
| `SoDam-RhinoGo-Codex`, `SoDam-RhinoGHCode-Codex`, `SoDam-RenderBoss-Codex` 는 Claude Code 용이 아니라 다른 호스트의 플러그인 형식이므로 "참고만" | RenderBoss는 Claude Code 용이 따로 있습니다(RhinoGo·RhinoGHCode는 해당 없음 — 그대로 둡니다) |

SoDam-TurnKey의 `catalog/tools.yaml`도 `id: "SoDam-RenderBoss-Codex"` 항목 하나만 옛 주소로 갖고 있습니다.

## 제안하는 정정 방향 (담당 세션이 판단)

1. 건축 **렌더 이미지 생성·편집·검수** 항목을 판별로 나눠 적기: Claude Code → `sodam-renderboss`, Codex → `codex/`의 `architectural-render-guard`, Antigravity → `agy/`.
2. "다른 호스트 전용" 목록에서 `SoDam-RenderBoss-Codex`를 빼기.
3. 주소는 `https://github.com/sodam-ai/SoDam-RenderBoss`로 바꾸기(TurnKey `source_url` 포함).
4. **설치 여부를 단정하지 말 것**: 설치·활성화돼 있는지 확인(Claude Code는 `claude plugin list`, Antigravity는 그 프로젝트의 `.agents/plugins/sodam-renderboss/` 등)한 뒤에만 "쓸 수 있다"고 말하게 하세요. 미설치인데 쓴 것처럼 말하는 것을 막으려는 기존 취지를 유지합니다.

## 겹침·충돌 점검 결과 (RenderBoss 쪽에서 확인한 사실 · 2026-11-20, 훅 범위는 2026-12-11 코드와 대조)

- `autonomy-team`의 `preservation-reviewer` 스킬은 **파일 변경·삭제의 원본 보존** 검토용이라 RenderBoss의 **건물 이미지 검수자**와 역할이 겹치지 않습니다.
- RenderBoss 훅(Claude Code판 `hooks/renderboss-hint.mjs`)은 말이 건축 이미지 작업처럼 보이면 **한 줄 안내**를 붙입니다(항상 종료코드 0, 파일 쓰기·네트워크 없음, 작업을 막지 않음). `autonomy-team`의 승인 기반 훅과 안내가 겹쳐 보일 수는 있습니다. 2026-11-20 점검에서는 두 훅이 서로의 동작을 바꾸는 것을 관찰하지 못했습니다.
- 판단은 입력의 **앞 3,000자**(정확히는 UTF-16 코드 단위 3,000개)만 보는 **낱말 조합**이라 정확하지 않습니다. "건축 시각화"·"건축 CG"·"archviz" 같은 분야 이름은 그 말만으로 안내가 붙어, "건축 시각화의 뜻은?" 같은 설명 질문에도 붙습니다. 그 밖에는 건축·건설·인테리어 낱말이나 건물 낱말(외관·파사드 등)이 그림 낱말(이미지·렌더 등)과 함께 있을 때, 건축·건설·인테리어 낱말이 "AI"와 함께 있을 때 등입니다.
- 그 앞 3,000자 안에 영상·도면·CAD/BIM·3D 관련 낱말(정해진 제외어 목록: 영상·도면·스케치업·레빗·video·cad·bim·3d·dwg 등)이 있으면 안내하지 않습니다(`archviz-router`가 맡는 영역과 분리). 제외어가 그 뒤에만 있으면 안내가 붙을 수 있습니다.

## 알아 둘 한계

- RenderBoss는 그림을 직접 그리지 않습니다. 지시서를 만들고, 그림은 사용자가 고른 도구(Codex, Antigravity, 이 PC의 ComfyUI)가 그리며, 돌려받은 결과를 검증합니다(0.1.4부터).
- Claude Code판의 자동 호출(훅 안내·스킬·검수자)은 2026-11-26 새 세션에서 확인했습니다. 0.2.0은 2026-12-11 새 세션에서 스킬·검수자가 읽히는 것까지 확인했습니다.
