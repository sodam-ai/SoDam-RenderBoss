# plan_compare 호출 계약 (도면·모델 표 비교)

[English](plan_compare-contract.en.md) · [README 8.8](../README.md#88-plan_comparepy-도면모델-표-비교)

`scripts/plan_compare.py` 는 같은 모양의 **평면 표 두 장**(도면에서 읽은 표, 3D 모델에서 다시 읽은 표)에서 벽·문·창이 **서로 짝이 되는지 세고, 짝에서 위치 차·벽 길이 차·문·창 폭 차를 계산해 범주별 개수·중앙값·최댓값(정수 mm)으로만 알려 주고, 못 본 것을 적는** 참고 도구입니다. (v0.9.0 부터 들어 있습니다. 일부만 읽은 표 `schema: 2` 는 v0.10.0 부터, 겹친 그림 `--picture` 는 v0.11.0 부터입니다.) 짝은 "서로 가장 가까운 것"일 뿐 진짜 대응 요소로 확인된 것이 아닙니다. 판정하지 않고, 파일을 열거나 쓰지 않고, 인터넷을 쓰지 않으며, 표준 라이브러리만 씁니다. 보고서에는 언제나 `human_review_required: true` 와 `hints only, never a verdict or a block` 이 들어 있습니다. **모든 숫자는 사람이 볼 힌트이며 종료 코드 0 을 통과로 읽으면 안 됩니다.**

표의 모양은 소담 쪽 계약 `plan_evidence` v1 만 따릅니다(단위 mm, 정수만). 소담 프로그램의 코드는 이 저장소에 없고, 입력 읽기(JSON 해석)도 이 저장소에서 표준 라이브러리로 새로 구현했습니다.

## 호출

입력은 **표준 입력(stdin)으로 JSON 한 덩어리**입니다. 명령줄 인자는 `-h`·`--help`(도움말, 종료 0)와 `--picture`([겹친 그림](#겹친-그림---picture)) 뿐이며(다른 인자는 `usage` 로 거부), 어떤 파일도 열거나 쓰지 않습니다.

```powershell
cmd /c "python scripts\plan_compare.py < C:\work\pair.json"
```

PowerShell 의 `|` 로 넘기면 글자 인코딩이 바뀔 수 있어, 파일을 그대로 넣는 `cmd /c` 와 `<` 를 권합니다.

```json
{"drawing": <표>, "model": <표>, "plan_align": <맞춤 입력>}
```

세 칸이 모두 있어야 하고 다른 칸이 있으면 거부합니다. `drawing` 과 `model` 은 plan_evidence v1 표(`tool`·`schema`·`unit`·`units_source`·`scale`·`floors`·`walls`·`rooms`·`doors`·`windows`, 선택 `independent_sources`·`rounded`)입니다. 일부만 읽은 표는 `schema: 2` 입니다([미완성 표](#미완성-표schema-2)). 따로 적지 않은 아래 설명은 두 표가 모두 `schema: 1` 인 경우입니다.

읽는 규칙(어기면 종료 2):

- 숫자는 정수만입니다. `01`·`+1` 은 `json_syntax`, 소수·지수·`-0` 은 `integer_form` 입니다.
- 짝이 맞는 서로게이트 쌍(`\uD83D\uDE00` 같은 글자 하나)은 받고, 짝 없는 반쪽은 `encoding` 입니다.
- 같은 키가 두 번(보기만 같은 것 포함)이면 `duplicate_key`, 깊이 9단 초과는 `depth`, 글 64자 초과는 `string_too_long` 입니다.
- **전체 입력**이 바이트 한도(아래)를 넘으면 읽는 도중 곧바로 `stdin_too_big` 이며, 파이프가 열려 있어도 10초를 기다리지 않습니다. 표 하나·맞춤 입력의 한도(`table_too_big`)는 다 읽어 해석한 뒤에 판단합니다.
- 읽기 시간 10초는 첫 바이트를 기다리기 시작한 때부터 셉니다. 입력의 끝을 본 시각이 10초를 넘으면 `stdin_timeout` 입니다(10.000초 딱 맞으면 통과).

## 맞춤 입력 `plan_align`

두 표에서 **같은 자리**를 가리키는 점을 3개 이상(64개까지) 적습니다.

```json
{"floor": "1F", "drawing_digest": "<hex 64자>", "model_digest": "<hex 64자>",
 "points": [{"drawing": [x, y], "model": [x, y],
             "refs": {"category": "walls", "drawing": "<id>", "model": "<id>"}}, ...]}
```

- `drawing_digest`·`model_digest` 는 이 한 쌍의 표에 맞춤 입력을 묶는 지문입니다. 끝난 보고(종료 0·1)의 `digests` 에 나오므로, 먼저 한 번 돌려 받은 값을 적습니다. 도움말(종료 0)과 입력 거부(종료 2) 출력에는 지문이 없습니다.
- 점의 `refs` 는 그 점이 놓인 요소를 가리킵니다: `category`(`walls`·`doors`·`windows`), 도면 표의 요소 id(`drawing`), 모델 표의 요소 id(`model`). id 는 계약 규칙(`[a-z0-9_-]` 1~64자)입니다. 점은 그 요소의 자리(벽은 두 끝점 중 하나, 문·창은 위치) 위에 **정확히** 있어야 하고, 요소는 `floor` 와 같은 층이어야 하며, 같은 요소를 두 점이 가리킬 수 없습니다.
- `refs` 의 모양이 틀리면(모르는 키·범주, id 모양) `align_shape` 로, 가리킨 요소가 없거나 다른 층이거나 점이 그 요소의 자리 위가 아니거나 같은 요소를 두 번 가리키면 `align_mismatch` 로 맞춤을 거부합니다.
- `refs` 를 생략하거나 일부 점에만 적거나 한쪽 표의 id 만 적어도 맞춤은 받아들이지만(적은 쪽은 위 규칙대로 검증하며 값이 틀리면 `align_mismatch`), **차이 수치는 내지 않고** 사유 `align_refs_missing` 을 적습니다. 가리킨 요소의 자리 칸을 모르면 `align_refs_unverifiable` 입니다(아래).
- 도구는 **이동량만** 구합니다(점마다 이동량의 평균, `align.numbers.shift_mm`). 배율·회전은 고치지 않고 아무것도 보정하지 않습니다.
- 거부 이유 8가지(`align.reason`): `align_shape`(모양 오류) · `align_mismatch`(층·지문이 안 맞거나 `refs` 가 틀림) · `align_too_few`(3점 미만) · `align_duplicate`(같은 점 반복) · `align_points_too_close`(점 사이가 2000 mm 미만) · `align_collinear`(점이 한 줄 위) · `align_scale_anomaly`(같은 두 점 사이 거리가 도면과 모델에서 20 mm 넘게 다름) · `align_residual_too_large`(평균 이동 뒤에도 20 mm 넘게 어긋나는 점이 있음).

## 단위 표시(`tables` 의 `units_*`)

보고의 `tables.drawing`·`tables.model` 은 표의 `units_source` 를 그대로 싣고 `units_trust` 를 함께 냅니다.

| `units_source` | `units_trust` | 뜻 |
|---|---|---|
| `confirmed` | `confirmed` | 표에 `confirmed` 라고 적혀 있다는 뜻입니다. **사용자 선언일 수 있고, 표만으로는 확인 근거를 알 수 없습니다**(단위 표시가 없는 도면을 사용자가 mm 로 읽겠다고 선언한 경우도 여기). `units_note` 칸(영문)이 함께 나옵니다 |
| `header` | `low` | 파일 머리말(header)에서 읽은 값입니다 |
| `unknown` | `none` | 단위를 모릅니다. 비교하지 않고 멈춥니다(`units_unknown`) |

`confirmed` 를 "도면에서 확인됨"이나 "사용자가 확인함"으로 옮기지 마세요. 치수를 대조했다는 뜻도 아닙니다. 벽 두께나 치수 한 곳을 도면과 대조하세요. `units_note` 는 `confirmed` 일 때만 있으며, 판정과 종료 코드는 달라지지 않습니다.

## 상태와 종료 코드

| `state` | 뜻 | 종료 |
|---|---|---|
| `compared` | 짝을 찾아 보고서를 냈습니다 | 0 |
| `compared_empty` | 비교는 했지만 짝이 하나도 없습니다(`compare.empty_reason`: `table_empty` 또는 `no_pairs`) | 0 |
| `compared_partial` | 미완성 표가 있는 비교입니다(짝 수와 상관없음, 아래 [미완성 표](#미완성-표schema-2)) | 0 |
| `stopped_unknown` | 층·단위·축척을 모릅니다(`stop.reason`: `floor_unknown`·`units_unknown`·`scale_unknown`) | 1 |
| `shape_invalid` | 표 모양이 계약과 다릅니다(`reasons` 에 이유 코드와 위치만. 적은 글은 되풀이하지 않음) | 1 |
| `align_rejected` | 맞춤 입력을 받지 않았습니다 | 1 |

**종료 코드 2 는 입력을 거부했을 때입니다.** 입력을 읽지 못한 경우뿐 아니라 **계산을 끝내지 못한 경우**(`compute_timeout`: 계산 시간 10초는 첫 단계부터 마지막까지 센 시간)도 2 이고, 한 줄 JSON(`error: input_rejected`, 고정된 `cause`)만 나옵니다. 이 한 줄에는 지문과 한도(`thresholds`)가 없습니다. 지문·`thresholds`·`limits` 는 끝난 보고(종료 0·1)에만 있습니다. `cause` 17가지: `usage`·`stdin_is_terminal`·`stdin_empty`·`stdin_timeout`·`stdin_too_big`·`encoding`·`json_syntax`·`duplicate_key`·`depth`·`string_too_long`·`integer_form`·`too_many_items`·`input_shape`·`table_too_big`·`compute_timeout`·`interrupted`·`internal`.

**종료 0 은 보고서를 끝까지 만들었다는 뜻일 뿐**이며(`exit_note`), 숫자가 좋다는 뜻이 아닙니다. 종료 1 은 보고서는 나왔지만 **아무것도 비교하지 않았다**는 뜻입니다.

`stopped_unknown`·`shape_invalid`·`align_rejected` 의 `summary` 는 "nothing was compared: everything stays unconfirmed, check before use" 이고 `unconfirmed_total` 은 `null`, `unseen_causes` 는 비어 있습니다. `unseen_report` 의 항목 id 는 입력 1(도면 표)=`id 1`, 입력 2(모델 표)=`id 2` 이며, 비교하지 않았으니 두 항목 모두 `reason: unknown_value`·`how: not_checked` 입니다.

## 미완성 표(`schema: 2`)

도면이나 모델을 **일부만 읽은 표**는 `schema: 2` 이고 맨 위에 `coverage` 칸이 반드시 있어야 합니다(`schema: 1` 표에는 있으면 안 됩니다). `coverage` 는 `floors`·`walls`·`rooms`·`doors`·`windows` 다섯 키만 가지며 값은 다음 중 하나입니다. v0.10.0 부터 쓸 수 있습니다.

| 값 | 뜻 |
|---|---|
| `complete` | 빠짐없이 읽음(빈 배열이면 확인된 0) |
| `partial` | 읽은 항목만 담음(1개 이상, 실제는 더 있을 수 있음) |
| `unread` | 모름. 배열은 빈 배열이어야 하며 **0 이 아닙니다** |

**표 전체를 거부하는 경우**(`shape_invalid`, 이유 코드 `COVERAGE`): `coverage` 가 없거나 키·값이 위와 다름, `unread` 인데 항목이 있음, `partial` 인데 항목이 0개, 다섯 모두 `complete`, `floors` 가 `complete` 가 아님, `walls` 가 `unread` 이거나 자리를 아는(`segment_mm` 이 known) 벽이 하나도 없음. 모양 오류는 층·단위·축척 멈춤보다 먼저 판단합니다.

**보고서**: 두 표 중 하나라도 `schema: 2` 이면 끝난 보고(종료 0·1) 모두 `schema: 2` 이고 아래 칸이 더 있습니다. 입력 거부(종료 2)는 그대로입니다.

- `incomplete_input: true`, `baseline_use: "withheld"`, `limits` 에 `incomplete_input_not_for_baseline`, `summary` 앞에 `incomplete input: only what was read, not the whole drawing; `.
- `table_coverage`: `drawing`·`model` 각각의 `coverage` 사본. `schema: 1` 표이거나 `coverage` 모양이 틀렸으면 `null` 입니다(틀린 값은 되풀이하지 않습니다).
- `tables` 의 개수 이름은 `items` 가 아니라 `items_read`(읽은 수)이며, `unread` 범주는 0 이 아니라 `null` 입니다.

**비교한 보고**의 상태는 `compared_partial`(종료 0)입니다. 짝이 0개여도 `compared_empty` 를 쓰지 않습니다. 범주의 상태는 두 표 중 약한 쪽을 따릅니다.

| 상태 | 언제 | 짝·수치 |
|---|---|---|
| `compared` | 양쪽 `complete` | 냅니다 |
| `read_items_only` | 한쪽이라도 `partial`, `unread` 없음 | 읽은 항목끼리만 냅니다 |
| `not_compared` | 한쪽이라도 `unread` | 내지 않습니다(`null`) |

- `compare.count_status`: 다섯 범주의 개수 대조 상태. `compare.geometry_status`: 벽·문·창의 짝·수치 비교 상태이며 `rooms` 는 언제나 `not_compared` 입니다.
- `compare.whole_counts`: 전체 개수로 견줄 수 있는 범주(`compared`)만 `{drawing, model}` 수를 담고, 나머지는 `null` 입니다. `items_read` 를 전체 개수로 읽지 마세요.
- `compare.pairs_total` 은 `null` 이고, 읽은 범위의 짝 수는 `pairs_among_read_items` 입니다. 짝이 없으면 `empty_reason` 은 `no_pairs_among_read_items` 입니다.
- `compare.categories.<범주>.items` 의 `items` 도 `items_read` 로 적습니다.
- `unmatched` 는 "읽은 것 안에서 짝이 없음"입니다. 상대 요소를 읽지 못했을 수 있습니다(`pairing_note`).
- 못 본 것에 원인 3가지가 더 있습니다: `category_partly_read`(일부만 읽은 표·범주, 예 `drawing.walls`) · `category_not_read`(읽지 못한 표·범주) · `other_side_not_read`(상대가 읽지 못해 비교하지 못한 요소 위치, 예 `model.doors#1`).
- `unseen_report` 는 두 표 모두 `unknown_value`·`not_checked` 입니다.

**기준선에 쓰지 않습니다.** 3D 재독해가 `coverage` 를 그대로 잇는지와 기준선을 쓰는 쪽의 연동은 확인하지 않았습니다. 확인하기 전에는 이 보고를 기준선(score-gate)에 쓰지 않습니다. 이 보고를 사람에게 보여 줄 때는 "일부만 읽은 결과이며 도면 전체가 아니다"라는 말을 함께 보여 주세요.

## 문 종류 칸(`door_type`)

v0.10.1 부터 `doors[]` 항목에 선택 칸 `door_type` 을 받습니다(그 전 판은 표 전체를 거부합니다). 모양은 `{"state":"known","value":"hinged"|"sliding","basis":"drawing"|"user"}` 또는 `{"state":"unknown"}` 뿐이며, 칸이 없으면 unknown 과 같습니다. `not_in_key`, 목록 밖 값, 다른 모양은 `CELL_FORM`·`CELL_VALUE`, 문이 아닌 항목에 있으면 `ITEM_KEYS` 로 표 전체를 거부합니다. `schema` 1·2 모두 같습니다.

**문 종류는 대조하지 않습니다.** 한쪽 표에라도 이 칸이 있으면 끝난 보고(종료 0·1)의 `limits` 에 `door_type_not_compared` 가, `summary` 끝에 `; door types were not compared` 가 붙습니다. 짝·개수·수치는 칸이 없을 때와 같고 칸의 값은 보고에 옮기지 않습니다. `digests` 는 표 전체의 지문이라 칸을 넣으면 달라지므로, 맞춤 입력의 지문은 그 표로 만드세요.

## 반올림 표시 칸(`rounded`)

v0.12.0 부터 `drawing`·`model` 표의 맨 위에 선택 칸 `rounded` 를 받습니다(그 전 판은 표 전체를 거부합니다). 표를 만들기 전에 **일부 벽의 좌표나 두께를 1 mm 정수에 맞췄다**는 표시입니다. 모양은 다음 하나뿐입니다.

```json
"rounded": {"walls": ["w1", "w2"], "max_shift_um": 250}
```

- `walls`: 맞춘 벽의 id. 1개 이상, 같은 id 는 한 번만 씁니다. 그 표에 있고 위치 칸(`segment_mm`)을 아는 벽이어야 합니다.
- `max_shift_um`: 가장 많이 옮긴 거리. 1~500 의 정수이며 단위는 마이크로미터(µm, 1000분의 1 mm)입니다.

다른 모양, 모르는 키, 없는 벽 id 면 **표 전체를 거부**합니다(`shape_invalid`, 이유 코드 `ROUNDED`, 위치 `top`). `schema` 1·2 모두 같습니다.

**비교는 달라지지 않습니다.** 숫자, 짝, 허용 거리, 겹친 그림이 모두 그대로이며, 칸이 없는 표의 결과도 그대로입니다. 두 표의 모양이 맞고 한쪽에라도 이 칸이 있으면, 보고의 `rounded` 에 양쪽 값을 적은 그대로 싣습니다(`{"drawing": …, "model": …}`, 칸이 없는 쪽은 `null`). 둘 다 없으면 `rounded` 를 생략합니다. 표가 거부된 보고(`shape_invalid`)에는 싣지 않습니다. **`rounded` 가 있으면 적힌 벽을 사람이 확인하세요.** 이 도구는 얼마나 맞췄는지를 검증하지 않고 적힌 값을 옮기기만 합니다. `digests` 는 표 전체의 지문이라 칸을 넣으면 달라지므로, 맞춤 입력의 지문은 그 표로 만드세요.

## 무엇을 견주나

- 대상은 맞춤 입력의 **한 층**에 있는 벽·문·창입니다. 방(`rooms`)은 견주지 않고 개수만 못 본 것으로 셉니다.
- 모델 쪽 좌표에 이동량을 한 번 빼 준 뒤, **양쪽에서 서로 가장 가까운 후보끼리**, 거리가 1000 mm 이내일 때만 한 쌍으로 묶습니다. 벽은 선분의 가운데, 문·창은 위치로 잽니다.
- **벽의 방향(v0.12.1 부터).** 벽은 두 선의 방향 차이가 45도 이내(정확히 45도 포함)일 때만 짝 후보입니다. 벽을 어느 끝부터 적었는지는 상관없습니다. 45도보다 크게 엇갈려 가로지르는 벽은 짝이 되지 않고, 45도 이내로 교차하는 벽은 짝이 될 수 있습니다. **길이가 0인 벽은 방향이 없어 어느 방향의 벽과도 후보가 됩니다.**
- **거리가 같을 때(v0.12.1 부터).** 후보는 그대로 반경·방향·양쪽에서 가장 가까움으로 정합니다. 거리가 똑같은 후보가 여럿이면 그 안에서 먼저 **짝의 수가 가장 많게** 짓고, 짝 수가 같은 방법이 여럿이면 닮지 않은 정도의 합이 가장 작은 것을 고릅니다(벽: 방향·길이 차, 문·창: 폭 차. 한쪽만 폭을 읽은 짝은 가장 덜 닮은 것으로 칩니다). 표에 적은 순서를 바꿔도 짝 수와 수치는 같습니다. 서로 얽힌 후보가 한쪽에 64개를 넘는 큰 묶음에서는 짝 수는 똑같이 가장 많게 하지만, 닮은 것부터 짓고 모자란 짝만 바꿔 더하므로 닮음의 합이 가장 작지 않을 수 있습니다.
- **방향이 다른 벽만 가까울 때.** 두 벽이 짧은 쪽 길이에서 옆으로 20 mm 넘게 벌어지면 '방향이 다르다'고 봅니다. 어떤 벽의 가장 가까운 후보가 모두 방향이 다르면, **그 후보보다 20 mm 까지 더 먼 같은 방향 벽**도 모두 후보에 넣습니다(두 벽 사이 거리가 20 mm 이하라는 뜻이 아니라, 가장 가까운 후보와의 차이입니다). 조건은 두 끝점이 그 가장 가까운 후보보다 잘 맞고, 상대 벽도 그 벽을 받아야 합니다(그 벽이 상대의 가장 가까운 후보이거나, 상대도 같은 조건으로 그 벽을 받음). 후보는 두 벽이 각각 받는지만 보고 먼저 정하며, 누가 누구를 먼저 골랐는지는 보지 않습니다. 그 후보 안에서 ① 짝의 **수를 가장 많게** 하고, ② 같은 방향 후보가 새로 더해진 묶음(후보로 서로 이어진 벽들) 안에서는 **두 벽의 방향이 다른 짝의 수를 가장 적게** 하고(그 후보가 어디서 나왔는지는 보지 않습니다), ③ 끝점이 가장 잘 맞는 조합을 고릅니다. 같은 방향 후보가 하나도 생기지 않으면 아무것도 바뀌지 않고, 문·창의 짝은 언제나 그대로입니다.
- **각도는 따로 보고하지 않습니다.** 돌아간 벽은 `offset`·`length` 가 작을 수 있습니다. 벽 끝점 거리 `endpoint`(아래)를 참고로 보세요.
- **남는 한계.** 같은 방향 벽이 가장 가까운 후보보다 20 mm 넘게 더 멀면 가까운 것이 이깁니다. 옆 벌어짐이 20 mm 이하인 짧은 벽(1° 면 약 1.1 m 이하)은 방향이 같은 것으로 봅니다. 같은 방향 후보가 없는 돌아간 벽은 그대로 짝이 됩니다. 긴 벽(6 m 면 약 0.2°)은 조금만 어긋나도 '방향이 다른 벽'이 되어, 거의 겹치는 다른 벽이 있으면 그쪽과 짝이 될 수 있습니다. 서로 얽힌 후보가 한쪽에 64개를 넘으면 ②·③이 가장 좋은 조합이 아닐 수 있습니다.
- **반경 1000 mm 는 짝 후보만 제한합니다.** 도구는 어느 요소가 진짜 대응 요소인지 모릅니다. 그래서 엉뚱한 이웃과 짝이 될 수 있고, 진짜 대응 요소가 더 멀리 있으면 짝 없이(`unmatched`) 남을 수 있습니다. 보고서의 `compare.pairing_note` 가 이 점을 적습니다: `pairs are nearest neighbours within 1000 mm, not known counterparts; a wrong neighbour can be paired and a real counterpart farther away can stay unmatched; the angle between the two walls of a pair is not reported, so a turned wall can look close`. **최댓값이 작아도 어긋남이 작다는 뜻이 아닙니다.**
- 종료 0 보고에는 범주(`walls`·`doors`·`windows`)마다 짝 수(`pairs`), 맞춤에 쓴 짝의 수(`pairs_on_alignment_points`), 항목별 `items` 가 나옵니다: 전체 수(`items`), 층이 달라 뺀 수(`other_floor`), 칸을 모름(`cell_unknown`)·칸이 없음(`cell_absent`), 짝이 없음(`unmatched`), 짝이 된 수(`paired`).
- **차이 수치(`compare.stats`)**: 범주마다 벽은 `offset`·`length`·`endpoint`, 문·창은 `offset`·`width` 를 내며, 각각 `{n, median, max}`(짝 수 n, 중앙값, 최댓값)입니다. 모두 **정수 mm** 이고 부호가 없습니다.
  - 위치 차(`offset`): 벽 선분 가운데끼리, 문·창 위치끼리의 거리(모델은 이동량을 뺀 뒤)를 **올려서** 정수 mm 로 낸 값.
  - 끝점 거리(`endpoint`, 벽만, v0.13.0 부터): 두 벽의 끝점을 두 방향으로 짝지어 방향마다 먼 쪽 거리를 재고, 그중 작은 값(모델은 이동량을 뺀 뒤)을 **올린** 정수 mm. 가운데·길이가 같은 두 벽은 방향 차이가 끝점 차이로 드러날 수 있습니다. `offset` 보다 작지 않습니다. 표본은 `offset` 과 같습니다. 참고 수치이며 판정이 아니고 짝짓기를 바꾸지 않습니다.
  - 길이 차(`length`, 벽만): 두 선분 길이의 차를 올려서 정수 mm 로 낸 값. 문·창 폭 차(`width`): 폭의 차(정수 뺄셈).
  - 중앙값은 정렬한 n 개의 가운데 값이고, 짝수면 가운데 두 값의 평균을 0 에서 먼 쪽으로 반올림합니다. 표본이 0 개면 `n` 은 0, `median`·`max` 는 `null` 입니다(0 으로 채우지 않음).
  - 문·창의 폭 칸을 모르면 그 짝은 폭 표본에서만 빠지고, 그 요소는 `width_not_compared` 로 못 본 것에 적힙니다.
- **맞춤에 쓴 짝은 표본에서 뺍니다.** 짝은 먼저 정하고(빼고 다시 짝짓지 않습니다), 그 짝의 한쪽 요소라도 맞춤 점의 자리를 끝점(벽)·위치(문·창)로 가지고 있으면 표본에서 뺍니다. `refs` 가 가리킨 요소뿐 아니라 벽 모서리처럼 **같은 자리를 공유하는 다른 요소**도 포함합니다(좌표 일치로 셈). 빠진 짝은 `pairs_on_alignment_points` 로 세고 `align_used` 에 위치를 적습니다(짝 하나에 도면 쪽·모델 쪽 두 곳).
- **차이 수치를 내지 않는 경우**: 모든 맞춤 점이 두 표의 요소를 다 가리키지 않으면(`align_refs_missing`), 또는 가리킨 요소의 자리 칸을 모르면(`align_refs_unverifiable`) 맞춤에 쓴 요소를 다 알 수 없으므로 `compare.stats` 는 `null` 이고 `compare.stats_withheld.reason` 에 사유가 적히며 못 본 것에 `stats_withheld` 가 한 건 들어갑니다. 짝 수·`unmatched`·`align_used` 같은 세는 값은 그대로 나옵니다. 수치가 나올 때 `stats_withheld` 는 `null` 입니다.
- 허용치·합격선·"기준 이내" 같은 칸이나 값은 없습니다. 숫자만 나오며 판정이 아닙니다.
- 짝이 하나도 없으면(`compared_empty`: 멀리 떨어져 있거나, 다른 층이거나, 표가 비어 있음) 아무것도 재지 못한 것입니다.
- [겹친 그림](#겹친-그림---picture)은 두 표의 자리만 그리며 짝이나 짝 수치는 그리지 않습니다.

## 겹친 그림 (`--picture`)

v0.11.0 부터입니다. 인자 `--picture` 하나를 붙이면 같은 입력을 같은 방식으로 검사한 뒤, 숫자 대신 두 표를 겹친 SVG 그림을 표준 출력으로 냅니다. 도면은 빨간 굵은 선, 3D 모델은 그 위의 파란 가는 선이며, 모델은 받아들인 이동량만큼 옮기고 두 표를 같은 배율로 그립니다. 맞춤 입력의 한 층만 그립니다.

```powershell
cmd /c "python scripts\plan_compare.py --picture < C:\work\pair.json"
```

### 그림 읽는 법

| 그림에서 | 뜻 |
|---|---|
| 빨간 굵은 선·표시 | 도면에서 읽은 표 |
| 파란 가는 선·표시(위에 겹침) | 3D 모델에서 읽은 표 |
| 선 · 동그라미 · 네모 | 벽 · 문 · 창 |
| 왼쪽 위 네모 4개 | 차례로 벽 · 문 · 창 · 맞춤(두 표를 겹치는 기준점) |
| 빈 네모 | 그 칸에 알릴 표시가 없음(합격이라는 뜻이 아님) |
| × (앞 세 칸) | 한쪽이 못 읽어 그 종류는 양쪽 다 안 그림 |
| ○ (앞 세 칸) | 그 종류를 일부만 읽음 |
| 넷째 칸의 가로 막대 | 맞춤점이 두 표의 요소 이름(id)을 다 대지 않았거나, 이름 댄 요소의 자리를 모름 |
| 노란 테두리 | 이 층에서 빠진 것이 있음(못 읽은 종류나 자리를 모르는 것). ○만 있으면 테두리가 없을 수 있음 |

**그림은 합격 판정이 아닙니다.** 종류·폭·방향·두께, 방, 글자와 이름, 짝, 다른 층은 그림에 나오지 않습니다.

- 앞 세 칸의 × 와 ○ 는 두 표 중 약한 쪽을 따릅니다.
- 자리를 모르는 항목은 0 위치에 그리지 않고 뺍니다.
- 그림에는 고정된 낱말과 정수만 들어가며, 적어 넣은 글·이름·id 는 들어가지 않습니다. 크기 상한은 524,288 바이트입니다.

### 종료 코드

| 종료 | 나오는 것 |
|---|---|
| 0 | 그림 |
| 1 | 그림 없음: 비교할 수 없으면 일반 방식의 보고(멈춤·표 모양 오류·맞춤 거부), 한쪽에 그릴 것이 없으면 `error: no_picture`, `reason: nothing_to_draw` 한 줄 |
| 2 | 입력 거부(`--picture` 외의 인자는 `usage`), 또는 답을 다 보내지 못함 |

**끊긴 답 뒤에는 아무것도 덧붙지 않습니다.** 그림·보고·거절 한 줄이 보내는 중에 끊기면(받는 쪽이 닫힘, Ctrl+C 등) 종료 2 이고, 이미 나간 부분 뒤에 다른 글이 붙지 않습니다. 그래서 받은 글이 온전하다고 가정하지 말고 종료 코드를 먼저 보세요.

### 그림을 파일로 남기는 순서

도구는 파일을 쓰지 않습니다. 남기는 일은 부르는 쪽이 아래 순서로 합니다.

1. 도면·3D 모델 자료 폴더 **밖**에, 임시 파일을 **배타 생성**(같은 이름이 있으면 실패하는 방식)으로 새로 만들고 그림을 그 파일로 받습니다.
2. **종료 0** 이고, **파일 전체가 XML 로 해석**되며 `</svg>` 로 끝날 때만 다음으로 갑니다.
3. 새 이름으로 **게시**합니다. 그 이름이 이미 있으면 실패하는 방식(하드 링크 등)이어야 합니다. 먼저 이름이 있는지 보고 나서 옮기는 방식은 그 사이에 생긴 파일을 지울 수 있어 안 됩니다.

어느 단계든 실패하면 임시 파일만 지웁니다. `>` 로 바로 적으면 같은 이름의 파일이 지워지고 반쪽 파일이 남을 수 있습니다. 위 순서는 만든 표로 실행해 확인했습니다: 새 이름은 저장됨, 같은 이름과 종료 2 인 실행은 저장되지 않음. 하드 링크를 못 쓰는 디스크에서는 확인하지 않았습니다(미확인).

## 못 본 것(`unseen_causes`)

원인별로 프로그램이 센 수와 위치(`drawing.walls#2` 꼴)입니다. 위치 목록은 **최대 50개까지만 공개**하고(`scope_truncated` 가 `true` 면 잘린 것) 센 수는 전체입니다. 칸을 모르는 쪽이 있는지는 잘리기 전 전체 목록에서 양쪽 각각 판정하므로, 목록이 잘려도 그 쪽이 가려지지 않습니다. `summary` 는 종료 0 보고(`compared`·`compared_empty`)에서 `unconfirmed N remain, check before use` 이고(`unconfirmed_total` 은 그 N), 종료 1 보고에서는 `nothing was compared: everything stays unconfirmed, check before use` 이며 `unconfirmed_total` 은 null 입니다.

원인 11가지(`schema: 1` 의 종료 0 보고. 미완성 표의 3가지는 [미완성 표](#미완성-표schema-2)): `cell_unknown` · `cell_absent` · `width_not_compared`(문·창의 폭 칸을 모르는 요소) · `unmatched` · `align_used`(맞춤에 쓴 짝의 요소 위치, 짝 하나에 두 곳) · `other_floor` · `rooms_not_compared` · `stats_withheld`(차이 수치를 내지 않음, 한 건·위치 목록 없음) · `wall_reference_unknown`(벽 기준면을 계약이 정하지 않음) · `no_door_window_height_in_contract`(문·창 높이 칸이 계약에 없음) · `independent_sources_unconfirmed`. 뒤의 세 가지는 종료 0 보고에서 늘 한 건씩 들어갑니다. 종료 1 보고의 `unseen_causes` 는 비어 있습니다.

`independent_sources` 는 **언제나 false**입니다. 입력에 적혀 있어도 올리지 않으며 "독립 출처 미확인"으로만 셉니다. 두 표가 같은 그림에서 나왔는지는 이 도구가 알 수 없습니다.

`unseen_report` 는 UNSEEN-R 모양을 따릅니다. **짝이 하나도 없는 보고(`compared_empty`)와 종료 1 의 보고에서는 두 표 모두 `unknown_value`·`not_checked`** 입니다. 짝이 있는 보고(`compared`)에서는 `cell_unknown`·`cell_absent`·`width_not_compared` 가 있는 쪽만 `unknown_value`·`not_checked` 이고, 나머지는 `measured_only`(숫자로 잰 것이며, 그림을 눈으로 봤다는 뜻이 아님)입니다. `align_used`·`stats_withheld` 는 쪽을 미확인으로 바꾸지 않습니다.

## 한계

- **20 mm 는 맞춤 검사의 기준일 뿐입니다.** 기준은 둘입니다: 같은 두 점 사이의 거리가 도면과 모델에서 20 mm 넘게 다르면 `align_scale_anomaly`, 평균 이동을 뺀 뒤 점마다 남는 거리가 20 mm 넘으면 `align_residual_too_large`. 그래서 **20 mm 이하의 어긋남은 이 검사로 잡지 못하고**, 받아들여졌다고 두 표가 잘 맞는다는 뜻도 아닙니다(`align.note`). 짝을 짓는 반경(1000 mm)은 별개입니다.
- 방은 비교하지 않습니다.
- **읽지 못한 범주를 `schema: 1` 의 빈 배열로 만든 표는 구별할 수 없습니다.** 확인된 0 으로 읽히므로, 표를 만드는 쪽이 `schema: 2` 와 `coverage` 를 써야 합니다.
- **맞춤 점이 도면과 모델 양쪽에서 같이 틀리면 못 잡습니다.** 점은 사람이 정한 값입니다.
- 두 표가 독립된 출처인지는 알 수 없습니다(위).
- 벽은 기준면(중심선·바깥면 등)을 모르고 위치 차는 선분 가운데끼리만 잽니다. 벽 두께와 문·창 높이는 견주지 않습니다.
- **짝은 가장 가까운 이웃이지 확인된 대응 요소가 아닙니다.** 엉뚱한 이웃과 짝이 되어 작은 수치가 나올 수 있습니다. 수치는 이동량만 맞춘 뒤의 값이며 배율·회전은 고치지 않습니다.
- `scale` 은 표시용이고 계산에 쓰지 않습니다.
- 아래 표의 값 중 **`thresholds` 에 찍히는 것은 여섯 개**(`align_residual_mm`, `align_min_pair_mm`, `match_radius_mm`, `max_stdin_bytes`, `read_seconds`, `compute_seconds`)이며, 이 여섯은 **시작값(추정)**입니다. 끝난 보고(종료 0·1, 모든 상태)에만 찍히고 도움말과 입력 거부(종료 2) 출력에는 없습니다. 표 하나·맞춤 입력의 크기와 그 밖의 한도는 프로그램에 **고정되어 있고 출력하지 않습니다**.

| 시작값 | 값 |
|---|---|
| 맞춤 잔차(`align_residual_mm`) | 20 mm |
| 맞춤 점 사이 최소 거리(`align_min_pair_mm`) | 2000 mm |
| 짝 반경(`match_radius_mm`) | 1000 mm |
| 전체 입력(`max_stdin_bytes`) | 549,888 B |
| 읽기 시간 / 계산 시간(`read_seconds`·`compute_seconds`) | 각 10초 |

고정되어 출력하지 않는 한도: 표 하나 262,144 B, 맞춤 입력 24,576 B(전체 입력은 표 둘 + 맞춤 입력 + 바깥 JSON 여유 1,024 B), 목록 하나에 항목 1024개, 글 64자, 정수 절댓값 10⁹ 이하(숫자 10자리), 방 외곽 3~64점, 맞춤 점 64개, JSON 출력 256 KiB 이하입니다(그림 SVG 는 따로 524,288 B = 512 KiB). 한도를 넘으면 일부만 처리하지 않고 거부합니다. 보고서의 `limits` 목록(7가지, 미완성 표나 `door_type` 칸이 있으면 하나씩 더)은 한계를 이름으로 다시 알려 주는 칸이며, 지문처럼 도움말과 입력 거부 출력에는 없습니다.

## 실제 실행한 값

벽 4개·문 1개짜리 표 두 장(모델은 도면보다 가로 1000 mm·세로 500 mm 옮겨져 있고, 벽 `w4` 는 50 mm 더 길며, 문 폭이 50 mm 더 넓음)과 맞춤 점 3개(벽 `w1`·`w2`·`w3` 의 끝점, 점마다 `refs` 를 적음)로 돌렸습니다.

종료 0, `state: compared`, `align.numbers`: 이동량 `[1000, 500]`·잔차 0 mm·`points_used` 3. 짝 수: 벽 4(그중 3 은 맞춤에 쓴 짝)·문 1·창 0(`pairs_total` 5). `compare.stats`: 벽 `offset` n 1·중앙값 25·최댓값 25, 벽 `length` n 1·50·50, 벽 `endpoint` n 1·50·50, 문 `offset` n 1·0·0, 문 `width` n 1·50·50, 창은 n 0(`median`·`max` 는 `null`). 못 본 것: `align_used` 6곳과 `wall_reference_unknown`·`no_door_window_height_in_contract`·`independent_sources_unconfirmed` 각 1건, `summary`: `unconfirmed 9 remain, check before use`, `unseen_report` 두 표 모두 `measured_only`.

같은 표에서 점의 `refs` 를 모두 뺀 입력은 종료 0 이지만 `compare.stats` 가 `null`, `stats_withheld.reason` 이 `align_refs_missing` 입니다. 표본에서 빼는 기준은 요소 id 가 아니라 점의 좌표이므로 벽 3짝이 그대로 빠지고 `align_used` 는 같은 6곳이며, 못 본 것에 `stats_withheld` 가 한 건 더해져 `summary` 는 `unconfirmed 10 remain, check before use` 입니다. 모델 쪽 id 만 뺀 입력도 같은 결과이고, 적은 도면 쪽 id 를 없는 요소로 바꾸면 종료 1(`align_mismatch`)입니다. 사람의 도면이나 실제 3D 모델로는 시험하지 않았습니다(미확인).
