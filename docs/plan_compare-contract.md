# plan_compare 호출 계약 (도면·모델 표 비교)

[English](plan_compare-contract.en.md) · [README 8.8](../README.md#88-plan_comparepy-도면모델-표-비교)

`scripts/plan_compare.py` 는 같은 모양의 **평면 표 두 장**(도면에서 읽은 표, 3D 모델에서 다시 읽은 표)을 견주어 **어긋난 정도를 숫자로만** 알려 주는 참고 도구입니다(아직 Release 로 내지 않은 기능입니다). 판정하지 않고, 파일을 열거나 쓰지 않고, 인터넷을 쓰지 않습니다. 출력에는 언제나 `human_review_required: true` 와 `hints only, never a verdict or a block` 이 들어 있습니다. **모든 숫자는 사람이 볼 힌트이며 종료 코드 0 을 통과로 읽으면 안 됩니다.**

표의 모양은 소담 쪽 계약 `plan_evidence` v1 만 따릅니다(단위 mm, 정수만). 소담 프로그램의 코드는 이 저장소에 없고 계약의 모양만 새로 구현했습니다.

## 호출

입력은 **표준 입력(stdin)으로 JSON 한 덩어리**입니다. 명령줄 인자는 받지 않으며(`-h`·`--help` 만 도움말을 내고 종료 0), 어떤 파일도 열거나 쓰지 않습니다.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

PowerShell 의 `|` 로 넘기면 글자 인코딩이 바뀔 수 있어, 파일을 그대로 넣는 `cmd /c` 와 `<` 를 권합니다.

```json
{"drawing": <표>, "model": <표>, "plan_align": <맞춤 입력>}
```

세 칸이 모두 있어야 하고 다른 칸이 있으면 거부합니다. `drawing` 과 `model` 은 plan_evidence v1 표(`tool`·`schema`·`unit`·`units_source`·`scale`·`floors`·`walls`·`rooms`·`doors`·`windows`, 선택 `independent_sources`)입니다.

## 맞춤 입력 `plan_align`

두 표에서 **같은 자리**를 가리키는 점을 3개 이상(64개까지) 적습니다.

```json
{"floor": "1F", "drawing_digest": "<hex 64자>", "model_digest": "<hex 64자>",
 "points": [{"drawing": [x, y], "model": [x, y]}, ...]}
```

- `drawing_digest`·`model_digest` 는 이 한 쌍의 표에 맞춤 입력을 묶는 지문입니다. 출력의 `digests` 에 항상 나오므로, 먼저 한 번 돌려 받은 값을 적습니다.
- 도구는 **이동량만** 구합니다(점마다 이동량의 평균). 배율·회전은 고치지 않고, 아무것도 보정하지 않습니다.
- 거부 이유 8가지(`align.reason`): `align_shape`(모양 오류) · `align_mismatch`(층이나 지문이 안 맞음) · `align_too_few`(3점 미만) · `align_duplicate`(같은 점 반복) · `align_points_too_close`(점 사이가 2000 mm 미만) · `align_collinear`(점이 한 줄 위) · `align_scale_anomaly`(두 점 사이 거리가 양쪽에서 20 mm 넘게 다름) · `align_residual_too_large`(이동 뒤에도 20 mm 넘게 어긋나는 점이 있음).

## 상태 5가지와 종료 코드

| `state` | 뜻 | 종료 |
|---|---|---|
| `compared` | 짝을 찾아 숫자를 냈습니다 | 0 |
| `compared_empty` | 비교는 했지만 짝이 하나도 없습니다(`compare.empty_reason`: `table_empty` 또는 `no_pairs`) | 0 |
| `stopped_unknown` | 층·단위·축척을 모릅니다(`stop.reason`: `floor_unknown`·`units_unknown`·`scale_unknown`). 모두 UNKNOWN | 1 |
| `shape_invalid` | 표 모양이 계약과 다릅니다(`reasons` 에 이유 코드와 위치만. 적은 글은 되풀이하지 않음) | 1 |
| `align_rejected` | 맞춤 입력을 받지 않았습니다 | 1 |

입력을 읽지 못하면 **종료 2** 와 한 줄 JSON(`error: input_rejected`, 고정된 `cause`)입니다: `usage`·`stdin_is_terminal`·`stdin_empty`·`stdin_timeout`·`stdin_too_big`·`encoding`·`json_syntax`·`duplicate_key`·`depth`·`string_too_long`·`integer_form`·`too_many_items`·`input_shape`·`table_too_big`·`compute_timeout`·`interrupted`·`internal`.

**종료 0 은 보고서를 끝까지 만들었다는 뜻일 뿐**이며(`exit_note`), 숫자가 좋다는 뜻이 아닙니다.

## 무엇을 견주나

- 대상은 맞춤 입력의 **한 층**에 있는 벽·문·창입니다. 방(`rooms`)은 견주지 않고 개수만 못 본 것으로 셉니다.
- 모델 쪽 좌표에 이동량을 한 번 빼 준 뒤, **양쪽에서 서로 가장 가까운 것끼리**, 거리가 1000 mm 이내일 때만 한 쌍으로 묶습니다. 벽은 선분의 가운데, 문·창은 위치로 잽니다.
- `offset_mm`(쌍의 거리: `median`·`max`)과, 벽은 `length_diff_mm`(길이 차), 문·창은 `width_diff_mm`(폭 차)를 냅니다. 폭을 모르는 쌍은 `width_not_compared` 로 셉니다.
- 항목별 `items` 에 층이 달라 뺀 수(`other_floor`), 칸을 모름(`cell_unknown`)·칸이 없음(`cell_absent`), 짝이 없음(`unmatched`), 짝이 된 수(`paired`)가 나옵니다.

## 못 본 것(`unseen_causes`)

원인별로 프로그램이 센 수와 위치(`drawing.walls#2` 꼴, 50개까지)입니다. 보고서 맨 위 `summary` 는 `unconfirmed N remain, check before use` 로 시작합니다. 원인: `cell_unknown` · `cell_absent` · `unmatched` · `other_floor` · `rooms_not_compared` · `wall_reference_unknown`(벽 기준면을 계약이 정하지 않음) · `no_door_window_height_in_contract`(문·창 높이 칸이 계약에 없음) · `independent_sources_unconfirmed`.

`independent_sources` 는 **언제나 false**입니다. 입력에 적혀 있어도 올리지 않으며 "독립 출처 미확인"으로만 셉니다. 두 표가 같은 그림에서 나왔는지는 이 도구가 알 수 없습니다.

`unseen_report` 는 UNSEEN-R 모양을 따르며, 이 도구는 숫자로만 잰 것(`measured_only`)을 적고 영상·그림을 눈으로 봤다는 뜻이 아닙니다.

## 한계

- **20 mm 이하의 어긋남은 못 잡습니다.** 맞춤 검사는 20 mm 넘게 어긋날 때만 거부합니다. 받아들여졌다고 두 표가 잘 맞는다는 뜻이 아닙니다(`align.note`).
- 방은 비교하지 않습니다.
- **맞춤 점이 도면과 모델 양쪽에서 같이 틀리면 못 잡습니다.** 점은 사람이 정한 값입니다.
- 두 표가 독립된 출처인지는 알 수 없습니다(위).
- 벽은 기준면(중심선·바깥면 등)을 모르고 중간점으로만 견줍니다. 문·창 높이는 계약에 없어 견주지 않습니다.
- `scale` 은 표시용이고 계산에 쓰지 않습니다.
- 아래 값은 모두 **시작값(추정)**이며 출력의 `thresholds` 에 다시 적힙니다.

| 시작값 | 값 |
|---|---|
| 맞춤 잔차(`align_residual_mm`) | 20 mm |
| 맞춤 점 사이 최소 거리(`align_min_pair_mm`) | 2000 mm |
| 짝 반경(`match_radius_mm`) | 1000 mm |
| 표 하나 / 맞춤 입력 / 전체 입력 | 262,144 B / 16,384 B / 540,672 B |
| 읽기 시간 / 계산 시간 | 각 10초 |

그 밖에 범주(벽·문·창·방·층)마다 항목 1024개, 글 64자, 정수 절댓값 10⁹ 이하, 방 외곽 3~64점, 출력 256 KiB 이하입니다. 한도를 넘으면 일부만 처리하지 않고 거부합니다.

## 실제 실행한 값

벽 3개·문 1개짜리 표 두 장(모델은 도면보다 가로 1000 mm·세로 500 mm 옮겨져 있고, 벽 하나가 50 mm 더 길고, 문 폭이 50 mm 더 넓음)과 맞춤 점 3개로 돌렸습니다.

종료 0, `state: compared`, `align.numbers`: 이동량 `[1000, 500]`·잔차 0 mm. 벽 쌍 3개: `offset_mm` 중앙값 0·최대 25, `length_diff_mm` 중앙값 0·최대 50. 문 쌍 1개: `offset_mm` 0, `width_diff_mm` 50. 못 본 것 3건(`wall_reference_unknown`·`no_door_window_height_in_contract`·`independent_sources_unconfirmed`), `summary`: `unconfirmed 3 remain, check before use`. 사람의 도면이나 실제 3D 모델로는 시험하지 않았습니다(미확인).
