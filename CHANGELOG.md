# SoDam RenderBoss 변경 이력

[English](CHANGELOG.en.md) · [전체 업데이트 내역](README.md)

각 항목에 변경 당시 세 판의 버전을 함께 적었습니다.

## Claude Code 0.2.6 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- [전송·납품 안내문](docs/transfer-and-delivery.md)에 전송마다 작성하는 고지 양식과 납품 전 권리 확인표를 추가했습니다. AI 사용을 미리 알리는 문안과 납품물에 표시할 문안을 따로 실었습니다. 법률 자문 전의 AI 초안입니다.
- Claude Code는 설치할 때 README 사본을 저장하므로 새 안내문을 전달하기 위해 버전을 올렸습니다. 실행 코드와 Codex·Antigravity 설치 패키지는 그대로입니다. Codex 안내 훅을 다시 승인할 필요는 없습니다.

## Claude Code 0.2.5 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- Claude Code판에서 `--allow-remote`로 원격 ComfyUI에 연결할 때 서버에 업로드 사본이 남는다고 알립니다. HTTP를 쓰면 전송 내용이 암호화되지 않는다는 경고도 표시합니다. 안내 후 작업은 계속됩니다.
- 세 판 안내서에 외부로 보내는 자료, 결과 파일에 남는 PC 경로, 납품 전 확인할 권리를 설명했습니다.

## Claude Code 0.2.4 (2026-12-15)

Codex `0.2.5+codex.20261215145206` · Antigravity 0.1.5

- 저장에 실패하면 이번 작업이 만든 기록, 지시문, 결과 이미지, 미리보기만 지웁니다. 파일이 교체됐거나 파일 번호를 확인할 수 없으면 남겨 둡니다. 남은 파일을 확인하고 새 작업 이름이나 시도 번호로 다시 실행하세요.
- 이 버전의 Codex판으로 갱신할 때는 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.2.3 (2026-12-15)

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.4

- ComfyUI 연결 도구와 Antigravity 비율 조정 도구는 저장 실패 후 파일을 지우기 전에 파일 번호, 크기, 수정 시각을 대조합니다. 값이 바뀐 파일은 보존합니다.
- 안내 시험은 Windows와 Linux의 스크립트 경로를 모두 확인합니다. Codex판은 문서만 바뀌었습니다.

## Antigravity 0.1.3 (2026-12-14)

Claude Code 0.2.2 · Codex `0.2.4+codex.20261214150716`

- Antigravity판에 로고를 추가해 `agy plugin validate --strict`에서 로고가 없다는 안내가 사라졌습니다. Claude Code판과 Codex판은 그대로입니다.

## Claude Code 0.2.2 (2026-12-14)

Codex `0.2.4+codex.20261214150716` · Antigravity 0.1.2

- 작업 준비와 마무리, 미리보기 저장, Antigravity 비율 조정 때 저장 위치에 끊어진 링크가 있으면 쓰기를 멈춥니다. ComfyUI는 임시 파일에 무작위 이름을 붙이고 저장 실패 시 이번 실행이 만든 파일만 지웁니다.
- GitHub 자동 시험에 Python 3.11과 3.15를 추가하고 시험 도구를 특정 커밋으로 고정했습니다. 이 Codex판으로 갱신할 때는 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.2.1 (2026-12-12)

Codex `0.2.3+codex.20261211202217` · Antigravity 0.1.1

- 세 판 모두 첫 실행에서 설치한 Pillow를 바로 사용합니다. 같은 이름으로 작업 두 건을 동시에 준비해도 지시문이 덮어써지지 않습니다. `--verify`도 끊어진 링크에 결과를 쓰지 않습니다.
- Pillow가 없는 환경을 자동 시험에 추가했습니다. 이 Codex판으로 갱신할 때는 안내 훅을 한 번 다시 승인해야 합니다.

## Claude Code 0.2.0 (2026-12-11)

Codex `0.2.2+codex.20261207224351` · Antigravity 0.1.0

- 기존 Codex판과 변경 이력을 `codex/`로 옮겼습니다. 새 Antigravity판은 프로젝트별로 설치할 수 있으며, 이미지에 여백을 더해 전송하고 결과를 원래 크기로 잘라 되돌립니다.
- 세 판이 공유하는 파일을 대조하는 시험을 추가했습니다. Claude Code판의 동작은 그대로입니다.
