#!/usr/bin/env bash
# SessionStart hook (방식 2: 입력 전 화면에 목록 표시)
# - systemMessage: 켜자마자 사용자에게 보여줄 페르소나 목록
# - additionalContext: 첫 입력을 페르소나 선택으로 해석하라는 지시 + personas.md 전문
set -euo pipefail

PERSONA_FILE="$HOME/.claude/personas.md"
[ -f "$PERSONA_FILE" ] || exit 0

# '## 제목' 줄에서 페르소나 이름 추출
NAMES="$(grep -E '^## ' "$PERSONA_FILE" | sed 's/^## //' || true)"

# 번호 매긴 메뉴 텍스트 구성
MENU="어떤 개발자로 답할까요? (번호나 이름을 입력하세요)"
i=1
while IFS= read -r name; do
  [ -z "$name" ] && continue
  MENU="$MENU"$'\n'"   $i) $name"
  i=$((i + 1))
done <<< "$NAMES"

PERSONAS="$(cat "$PERSONA_FILE")"

read -r -d '' INSTRUCTION <<'EOF' || true
세션 시작 지시: 방금 사용자에게 아래 페르소나 선택 메뉴를 화면(systemMessage)으로 보여주었다.
- 사용자의 첫 입력을 페르소나 선택으로 해석한다. 첫 입력이 번호나 페르소나 이름이면
  personas.md에서 해당 페르소나를 찾아 채택하고 한 줄로 확인한 뒤 그 지침을 세션 내내 적용한다.
- 만약 첫 입력이 페르소나 선택이 아니라 곧바로 작업 요청이면, 답하기 전에 먼저
  AskUserQuestion 툴로 페르소나를 다시 물어본다.
- 선택된 페르소나 본문 지침을 이 세션 내내 유지하며 적용한다.

[personas.md 전문]
EOF

CTX="$INSTRUCTION"$'\n'"$PERSONAS"

jq -n --arg msg "$MENU" --arg ctx "$CTX" \
  '{systemMessage: $msg, hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $ctx}}'
