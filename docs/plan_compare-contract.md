# plan_compare 호출 계약 (도면·모델 표 비교)

[English](plan_compare-contract.en.md) · [README 8.8](../README.md#88-plan_comparepy-도면모델-표-비교)

`scripts/plan_compare.py` 는 같은 모양의 **평면 표 두 장**(도면에서 읽은 표, 3D 모델에서 다시 읽은 표)에서 벽·문·창의 **자리와 길이·폭 차이를 숫자로만** 알려 주는 참고 도구입니다(아직 Release 로 내지 않은 기능입니다). 판정하지 않고, 파일을 열거나 쓰지 않고, 인터넷을 쓰지 않으며, 표준 라이브러리만 씁니다. 보고서에는 언제나 `human_review_required: true` 와 `hints only, never a verdict or a block` 이 들어 있습니다. **모든 숫자는 사람이 볼 힌트이며 종료 코드 0 을 통과로 읽으면 안 됩니다.**

표의 모양은 소담 쪽 계약 `plan_evidence` v1 만 따릅니다(단위 mm, 정수만). 소담 프로그램의 코드는 이 저장소에 없고, 입력 읽기(JSON 해석)도 이 저장소에서 표준 라이브러리로 새로 구현했습니다.

## 호출

입력은 **표준 입력(stdin)으로 JSON 한 덩어리**입니다. 명령줄 인자는 받지 않으며(`-h`·`--help` 만 도움말을 내고 종료 0, 다른 인자는 `usage` 로 거부), 어떤 파일도 열거나 쓰지 않습니다.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

PowerShell 의 `|` 로 넘기면 글자 인코딩이 바뀔 수 있어, 파일을 그대로 넣는 `cmd /c` 와 `<` 를 권합니다.

```json
{"drawing": <표>, "model": <표>, "plan_align": <맞춤 입력>}
```

세 칸이 모두 있어야 하고 다른 칸이 있으면 거부합니다. `drawing` 과 `model` 은 plan_evidence v1 표(`tool`·`schema`·`unit`·`units_source`·`scale`·`floors`·`walls`·`rooms`·`doors`·`windows`, 선택 `independent_sources`)입니다.

읽는 규칙(어기면 종료 2):

- 숫자는 정수만입니다. `01`·`+1` 은 `json_syntax`, 소수·지수·`-0` 은 `integer_form` 입니다.
- 짝이 맞는 서로게이트 쌍(`\uD83D\uDE00` 같은 글자 하나)은 받고, 짝 없는 반쪽은 `encoding` 입니다.
- 같은 키가 두 번(보기만 같은 것 포함)이면 `duplicate_key`, 깊이 9단 초과는 `depth`, 글 64자 초과는 `string_too_long` 입니다.
- 한도(아래)를 넘은 입력은 파이프가 열려 있어도 10초를 기다리지 않고 곧바로 `stdin_too_big` 입니다.

## 맞춤 입력 `plan_align`

두 표에서 **같은 자리**를 가리키는 점을 3개 이상(64개까지) 적습니다.

```json
{"floor": "1F", "drawing_digest": "<hex 64자>", "model_digest": "<hex 64자>",
 "points": [{"drawing": [x, y], "model": [x, y],
             "refs": {"drawing": "walls:w1", "model": "walls:w1"}}, ...]}
```

- `drawing_digest`·`model_digest` 는 이 한 쌍의 표에 맞춤 입력을 묶는 지문입니다. 보고서(상태 5가지)의 `digests` 에 나오므로, 먼저 한 번 돌려 받은 값을 적습니다. 도움말(종료 0)과 입력 거부(종료 2) 출력에는 지문이 없습니다.
- **`refs` 는 점마다 고르는 칸입니다.** `카테고리:id` 꼴(`walls`·`doors`·`windows`)로, 그 점에 서 있는 요소를 도면 쪽·모델 쪽 각각 적습니다. 점은 벽이면 양 끝이나(정수일 때) 가운데, 문·창이면 그 위치여야 합니다.
  - 모양이 틀리면 `align_shape`, 그 층에 그런 요소가 없거나 점이 그 요소의 자리와 다르면 `align_mismatch` 입니다.
  - 맞춤에 쓴 요소는 맞춤을 맞출 때 이미 쓴 것이라 **차이 숫자에서 뺍니다**(`items` 의 `align_used`).
  - **점이 하나라도 요소를 적지 않으면** 차이 숫자는 모두 `null` 로 보류합니다(`compare.stats` 가 `held_points_not_linked`, 못 본 것에 `stats_held`). 모두 적었을 때는 `compare.stats` 가 `reported` 입니다.
- 도구는 **이동량만** 구합니다(점마다 이동량의 평균, `align.numbers.shift_mm`). 배율·회전은 고치지 않고 아무것도 보정하지 않습니다.
- 거부 이유 8가지(`align.reason`): `align_shape`(모양 오류) · `align_mismatch`(층·지문이 안 맞거나 `refs` 가 맞지 않음) · `align_too_few`(3점 미만) · `align_duplicate`(같은 점 반복) · `align_points_too_close`(점 사이가 2000 mm 미만) · `align_collinear`(점이 한 줄 위) · `align_scale_anomaly`(같은 두 점 사이 거리가 도면과 모델에서 20 mm 넘게 다름) · `align_residual_too_large`(평균 이동 뒤에도 20 mm 넘게 어긋나는 점이 있음).

## 상태 5가지와 종료 코드

| `state` | 뜻 | 종료 |
|---|---|---|
| `compared` | 짝을 찾아 보고서를 냈습니다 | 0 |
| `compared_empty` | 비교는 했지만 짝이 하나도 없습니다(`compare.empty_reason`: `table_empty` 또는 `no_pairs`) | 0 |
| `stopped_unknown` | 층·단위·축척을 모릅니다(`stop.reason`: `floor_unknown`·`units_unknown`·`scale_unknown`) | 1 |
| `shape_invalid` | 표 모양이 계약과 다릅니다(`reasons` 에 이유 코드와 위치만. 적은 글은 되풀이하지 않음) | 1 |
| `align_rejected` | 맞춤 입력을 받지 않았습니다 | 1 |

**종료 코드 2 는 입력을 거부했을 때입니다.** 입력을 읽지 못한 경우뿐 아니라 **계산을 끝내지 못한 경우**(`compute_timeout`: 계산 시간 10초는 첫 단계부터 마지막까지 센 시간)도 2 이고, 한 줄 JSON(`error: input_rejected`, 고정된 `cause`)만 나옵니다. 이 한 줄에는 지문과 한도가 없습니다. `cause` 17가지: `usage`·`stdin_is_terminal`·`stdin_empty`·`stdin_timeout`·`stdin_too_big`·`encoding`·`json_syntax`·`duplicate_key`·`depth`·`string_too_long`·`integer_form`·`too_many_items`·`input_shape`·`table_too_big`·`compute_timeout`·`interrupted`·`internal`.

**종료 0 은 보고서를 끝까지 만들었다는 뜻일 뿐**이며(`exit_note`), 숫자가 좋다는 뜻이 아닙니다. 종료 1 은 보고서는 나왔지만 **아무것도 비교하지 않았다**는 뜻입니다.

`stopped_unknown`·`shape_invalid`·`align_rejected` 의 `summary` 는 "nothing was compared: everything stays unconfirmed, check before use" 이고 `unconfirmed_total` 은 `null`, `unseen_causes` 는 비어 있습니다. `unseen_report` 의 항목 id 는 입력 1(도면 표)=`id 1`, 입력 2(모델 표)=`id 2` 이며, 비교하지 않았으니 두 항목 모두 `reason: unknown_value`·`how: not_checked` 입니다.

## 무엇을 견주나

- 대상은 맞춤 입력의 **한 층**에 있는 벽·문·창입니다. 방(`rooms`)은 견주지 않고 개수만 못 본 것으로 셉니다.
- 모델 쪽 좌표에 이동량을 한 번 빼 준 뒤, **양쪽에서 서로 가장 가까운 것끼리**, 거리가 1000 mm 이내일 때만 한 쌍으로 묶습니다. 벽은 선분의 가운데, 문·창은 위치로 잽니다.
- `offset_mm`(쌍의 거리: `median`·`max`)과, 벽은 `length_diff_mm`(길이 차), 문·창은 `width_diff_mm`(폭 차)를 냅니다. 쌍이 없거나 보류하면 `null` 입니다. 폭을 모르는 쌍은 `width_not_compared` 로 셉니다.
- 항목별 `items` 에 층이 달라 뺀 수(`other_floor`), 맞춤에 쓴 수(`align_used`), 칸을 모름(`cell_unknown`)·칸이 없음(`cell_absent`), 짝이 없음(`unmatched`), 짝이 된 수(`paired`)가 나옵니다.

## 못 본 것(`unseen_causes`)

원인별로 프로그램이 센 수와 위치(`drawing.walls#2` 꼴, 50개까지)입니다. 보고서 맨 위 `summary` 는 `unconfirmed N remain, check before use` 로 시작합니다. 원인 10가지: `cell_unknown` · `cell_absent` · `unmatched` · `other_floor` · `align_used`(맞춤에 쓴 요소를 숫자에서 뺌) · `rooms_not_compared` · `wall_reference_unknown`(벽 기준면을 계약이 정하지 않음) · `no_door_window_height_in_contract`(문·창 높이 칸이 계약에 없음) · `stats_held`(맞춤 점이 요소와 이어지지 않아 차이 숫자를 보류) · `independent_sources_unconfirmed`.

`independent_sources` 는 **언제나 false**입니다. 입력에 적혀 있어도 올리지 않으며 "독립 출처 미확인"으로만 셉니다. 두 표가 같은 그림에서 나왔는지는 이 도구가 알 수 없습니다.

`unseen_report` 는 UNSEEN-R 모양을 따릅니다. 비교한 보고서에서 한쪽 표에 칸을 모르는 항목이 있거나 숫자를 보류했으면 그쪽은 `unknown_value`·`not_checked` 이고, 아니면 `measured_only` 입니다. 이는 숫자로만 쟀다는 뜻이며 그림을 눈으로 봤다는 뜻이 아닙니다.

## 한계

- **20 mm 는 맞춤 검사의 기준일 뿐입니다.** 기준은 둘입니다: 같은 두 점 사이의 거리가 도면과 모델에서 20 mm 넘게 다르면 `align_scale_anomaly`, 평균 이동을 뺀 뒤 점마다 남는 거리가 20 mm 넘으면 `align_residual_too_large`. 그래서 **20 mm 이하의 어긋남은 이 검사로 잡지 못하고**, 받아들여졌다고 두 표가 잘 맞는다는 뜻도 아닙니다(`align.note`). 짝을 지은 뒤의 `offset_mm`·`length_diff_mm`·`width_diff_mm` 에는 이 기준을 쓰지 않습니다.
- 방은 비교하지 않습니다.
- **맞춤 점이 도면과 모델 양쪽에서 같이 틀리면 못 잡습니다.** 점은 사람이 정한 값입니다.
- 두 표가 독립된 출처인지는 알 수 없습니다(위).
- 벽은 기준면(중심선·바깥면 등)을 모르고 중간점으로만 견줍니다. 문·창 높이는 계약에 없어 견주지 않습니다.
- `scale` 은 표시용이고 계산에 쓰지 않습니다.
- 아래 값은 모두 **시작값(추정)**이며 보고서(상태 5가지)의 `thresholds` 에 다시 적힙니다. 도움말과 입력 거부 출력에는 없습니다.

| 시작값 | 값 |
|---|---|
| 맞춤 잔차(`align_residual_mm`) | 20 mm |
| 맞춤 점 사이 최소 거리(`align_min_pair_mm`) | 2000 mm |
| 짝 반경(`match_radius_mm`) | 1000 mm |
| 표 하나 / 맞춤 입력 / 전체 입력 | 262,144 B / 16,384 B / 540,672 B |
| 읽기 시간 / 계산 시간 | 각 10초 |

그 밖에 목록 하나에 항목 1024개, 글 64자, 정수 절댓값 10⁹ 이하(숫자 10자리), 방 외곽 3~64점, 맞춤 점 64개, 출력 256 KiB 이하입니다. 한도를 넘으면 일부만 처리하지 않고 거부합니다. 보고서의 `limits` 목록(6가지)은 한계를 이름으로 다시 알려 주는 칸이며, 지문처럼 도움말과 입력 거부 출력에는 없습니다.

## 실제 실행한 값

벽 4개·문 1개짜리 표 두 장(모델은 도면보다 가로 1000 mm·세로 500 mm 옮겨져 있고, 벽 `w4` 가 50 mm 더 길고, 문 폭이 50 mm 더 넓음)과 맞춤 점 3개(벽 `w1` 두 끝과 `w2` 한 끝, 모두 `refs` 적음)로 돌렸습니다.

종료 0, `state: compared`, `compare.stats: reported`, `align.numbers`: 이동량 `[1000, 500]`·잔차 0 mm·`points_linked` 3. 맞춤에 쓴 벽 2개(`w1`·`w2`)는 양쪽에서 빠지고(`align_used` 2), 나머지 벽 쌍 2개: `offset_mm` 중앙값 13·최대 25, `length_diff_mm` 중앙값 25·최대 50. 문 쌍 1개: `offset_mm` 0, `width_diff_mm` 50. 못 본 것 4가지 원인(`align_used`·`wall_reference_unknown`·`no_door_window_height_in_contract`·`independent_sources_unconfirmed`), `summary`: `unconfirmed 7 remain, check before use`(`align_used` 위치 4곳을 더한 값). 같은 입력에서 `refs` 를 모두 빼고 돌리면 종료 0 이지만 `compare.stats` 가 `held_points_not_linked` 이고 차이 숫자는 `null`, `summary` 는 `unconfirmed 4 remain, check before use` 였습니다. 사람의 도면이나 실제 3D 모델로는 시험하지 않았습니다(미확인).
