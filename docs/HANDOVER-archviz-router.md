# 인계 문서: SoDam-Agent `archviz-router` 표 정정 요청

> 대상: SoDam-Agent(autonomy-team) 담당 세션. **이 저장소(SoDam-RenderBoss)는 그 파일을 수정하지 않았습니다.** 아래는 정정해 달라는 요청일 뿐이며, 반영 여부와 방식은 담당 세션이 정합니다.
> 작성: 2026-11-20 · 근거: 읽기 전용 확인

## 무엇이 달라졌나

`plugins/autonomy-team/skills/archviz-router/SKILL.md` 가 RenderBoss 를 "Codex 전용"으로 적고 있습니다.

| 위치 | 현재 문구(요지) |
|---|---|
| 27행 | 건축 렌더 이미지 생성 → `SoDam-RenderBoss-Codex` / `skills/architectural-render-guard/SKILL.md` / "다른 호스트(Codex) 전용 플러그인 형식" |
| 57행 | `SoDam-RhinoGo-Codex`, `SoDam-RhinoGHCode-Codex`, `SoDam-RenderBoss-Codex` 는 Claude Code 용이 아니라 다른 호스트의 플러그인 형식이므로 "참고만" |

이제 **Claude Code 용 `sodam-renderboss` 플러그인**(저장소 `sodam-ai/SoDam-RenderBoss`, 공개(PUBLIC), 2026-12-09 확인)이 있습니다. 따라서 RenderBoss 에 한해 위 두 문장이 더 이상 맞지 않습니다. (RhinoGo·RhinoGHCode 는 해당 없음 — 그대로 둡니다.)

## 제안하는 정정 방향 (담당 세션이 판단)

1. 27행: 건축 **렌더 이미지 생성·편집·검수** 항목에 Claude Code 용 `sodam-renderboss`(스킬 `renderboss`, 서브에이전트 `renderboss-reviewer`)를 추가하고, Codex 판은 "Codex 호스트용"으로 구분해 병기.
2. 57행: `SoDam-RenderBoss-Codex` 를 "다른 호스트 전용" 목록에서 빼고, RenderBoss 는 Claude Code 용이 별도로 있다고 한 줄 덧붙임.
3. **설치 여부를 단정하지 말 것**: 플러그인이 설치·활성화돼 있는지는 `claude plugin list` 등으로 확인한 뒤에만 "쓸 수 있다"고 말하게 하세요(미설치인데 쓴 것처럼 말하는 것을 막으려는 기존 취지 유지).

## 겹침·충돌 점검 결과 (RenderBoss 쪽에서 확인한 사실)

- `autonomy-team` 의 `preservation-reviewer` 스킬은 **파일 변경·삭제의 원본 보존** 검토용이라 RenderBoss 의 **건물 이미지 검수자**와 역할이 겹치지 않습니다.
- RenderBoss 훅은 `UserPromptSubmit` 에서 건축 이미지 작업 말에만 **한 줄 안내**를 냅니다(항상 종료코드 0, 파일 쓰기·네트워크 없음, 작업을 막지 않음). `autonomy-team` 의 승인 기반 훅과 안내가 겹쳐 보일 수는 있으나 서로의 동작을 바꾸지 않습니다.
- RenderBoss 는 영상·CAD/BIM·3D 요청에는 반응하지 않습니다(`archviz-router` 가 맡는 영역과 분리).

## 알아 둘 한계

- RenderBoss 는 로컬 ComfyUI(Qwen-Image)가 켜져 있어야 이미지를 만들 수 있고, 꺼져 있으면 안내만 합니다(자동 기동 안 함).
- 자동 호출이 새 세션에서 실제로 되는지는 사용자가 직접 확인하는 단계(미완료)입니다.
