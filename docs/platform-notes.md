# 플랫폼 메모 (Windows 전용 부분과 macOS 확인 항목)

[English](platform-notes.en.md) · [루트 안내](../README.md)

> 기준: main `a1390ed` (2026-12-18, v0.4.4). 이 문서는 코드를 읽고 정리한 **정적 메모**입니다. macOS에서 실행한 결과가 아니며, 이 프로젝트는 Windows 11에서만 시험했습니다.

운영체제에 따라 달라지는 곳이 여러 파일에 흩어져 있어 한곳에 모았습니다. 줄 번호는 위 기준 커밋의 값이라 파일이 바뀌면 달라질 수 있으니 함수 이름으로 찾으세요.

## 1. 코드의 운영체제 분기

| 하는 일 | 위치 | 지금 동작 | macOS·Linux에서 확인할 것 |
|---|---|---|---|
| 같은 파일인지 확인한 뒤에만 지우기 | 함수 `same_output()`: `scripts/builtin_guard.py:466–471`, `codex/scripts/builtin_guard.py:468–473`, `agy/plugins/sodam-renderboss/scripts/builtin_guard.py:472–477` | 파일 번호(`st_ino`)가 없거나 0이면 거절합니다. `os.name == "nt"`(Windows)에서는 변경 시각(`st_ctime_ns`) 비교를 빼고, 그 밖에서는 함께 비교합니다. | 번호와 변경 시각이 다른 파일시스템(예: 네트워크 드라이브)에서 정상 결과를 지우지 못하고 남기는 쪽으로만 실패하는지(안전한 쪽) 확인 |
| ComfyUI 연결기의 같은 파일 확인 | 함수 `_same_temporary_file()`: `scripts/comfy_connector.py:373–378` | 위와 같은 규칙 | 위와 같음 |
| AGY 비율 도구의 같은 파일 확인 | 함수 `_unlink_if_same_file()`: `agy/plugins/sodam-renderboss/scripts/agy_ratio.py:139–144` | 위와 같은 규칙 | 위와 같음 |
| 링크(심볼릭 링크·정션) 판별 | 함수 `_is_link_like()`: `agy/install.py:44–53` | 심볼릭 링크 검사에 더해 Windows 정션(재분석 지점) 속성을 조건부로 읽습니다. | macOS에서는 심볼릭 링크와 상위 경로 검사만 쓰이므로 그 두 가지가 거절되는지 확인 |
| Codex 안내 훅 실행 명령 | `codex/hooks/hooks.json:8–9`, `codex/plugins/architectural-render-guard/hooks/hooks.json:8–9` | 일반 `command`는 슬래시 경로를 쓰고, `commandWindows`는 Node의 별도 실행식입니다. | macOS에서 일반 `command`가 공백이 든 경로에서도 도는지 확인 |

## 2. 자동 시험과 개발용 스크립트

| 하는 일 | 위치 | Windows 전용인 이유 | macOS 대응 |
|---|---|---|---|
| 자동 시험(CI) 환경 | `.github/workflows/tests.yml:22,32–35,59,78` | `windows-latest`, `core.autocrlf true`, 가상환경의 `Scripts/python.exe` | macOS 시험을 더하려면 별도 실행 환경을 만들고 `bin/python`을 씁니다. |
| 파일시스템 시험 | `tests/test_hook.py:164`, `agy/tests/test_install.py:71,531,546` | `fsutil`(대소문자 구분 설정), `_winapi.CreateJunction`(정션 만들기) | macOS는 대소문자 구분 여부가 다른 볼륨이 있으니 따로 검토 |
| Windows 오류 번호 시험 | `agy/tests/test_agy_ratio.py:63–72`, `agy/tests/test_install.py:39–48`, `codex/tests/test_builtin_guard.py:20–29` | 링크를 못 만드는 환경의 `winerror` 번호로 건너뜀 여부를 판정 | POSIX의 권한·미지원 오류 판정을 따로 유지 |
| 긴 경로 접두사 시험 | `tests/test_robustness.py:636` | `\\?\` 접두사는 Windows 전용(`os.name == "nt"`일 때만) | 해당 없음 |
| 개발자 발행 스크립트 | `codex/scripts/publish.ps1` | PowerShell 스크립트, 역슬래시 경로, 캐시 위치 | 일반 사용자는 쓰지 않습니다. macOS용은 CODEX_HOME과 홈 경로 기준으로 따로 만들어야 하며 안전 검사는 지우지 않습니다. |

## 3. 문서의 Windows 기준 안내

- 세 README의 설치·실행 예는 PowerShell 기준입니다. macOS 사용자는 터미널에서 `python3`와 가상환경의 `bin/` 경로로 바꿔 읽어야 합니다. 이 변환은 이 문서들에서 확인하지 않았습니다.
- 시험에 나오는 `C:/`·`D:/` 경로와 `.cmd`, `cmd /c`는 가짜 실행 파일을 흉내 내는 예시이며 실제 설치 경로를 가리키지 않습니다.

## 4. 사본 규칙을 지켜야 합니다

- 루트(Claude판) ↔ AGY판, Codex판 ↔ Codex 번들(`codex/plugins/…`)은 같은 파일을 두 곳에 둡니다. 한쪽만 고치면 `tests/test_edition_drift.py`와 `agy/tests/test_plugin_layout.py`가 실패합니다.
- 일부러 다른 파일(`PINNED`)은 지문으로 고정되어 있습니다. 위 표의 파일을 플랫폼 때문에 고칠 때는 상대 판에도 같은 수정이 필요한지 보고, 이유를 주석에 적은 뒤 지문을 갱신하세요.
- 루트와 Codex판 사이에서는 서로 복사하지 않습니다. 같은 수정이 필요하면 각 판에서 손으로 같은 수정을 합니다.

## 5. macOS에서 먼저 해 볼 것(모두 미확인)

1. `python3 -B -X utf8 -m unittest discover -s tests -t .` 를 저장소 루트에서 실행하고, `codex/`와 `agy/`에서도 각각 `python3 -B -X utf8 -m unittest discover -s tests`를 실행합니다. `winerror`·정션·`fsutil` 시험이 건너뛰어지는지, 실패하는 시험이 없는지 봅니다.
2. 위 1절의 "같은 파일 확인" 시험이 통과하는지 봅니다(파일 번호·변경 시각 규칙이 다르게 적용되는 곳).
3. Codex 안내 훅의 일반 `command`가 공백이 든 경로에서도 도는지, `hooks.json`의 슬래시 경로가 맞는지 봅니다.
4. `agy/install.py`의 설치·업데이트·제거와 심볼릭 링크 거절을 임시 프로젝트 폴더에서 실행해 봅니다.
