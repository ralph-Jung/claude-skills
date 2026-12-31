# claude-skills

Claude Code 개인 스킬 백업 (`~/.claude/skills`).

## 포함된 커스텀 스킬
| 스킬 | 설명 |
|---|---|
| `api-spec` | 세션에서 구현한 API를 코드 기준으로 노션 API 명세서 DB 페이지에 작성 |
| `notion` | Notion API CLI (`notion.py`) — 조회·검색·수정·생성. MCP 대신 사용해 토큰 절약 |
| `commit-skills` | 커밋 컨벤션에 맞춘 커밋 |
| `create-branch` | `develop` 기준 브랜치 생성 |
| `create-issue` | GitHub 이슈 생성 |
| `create-pr` | 커밋 메시지 기반 PR 생성 |
| `note` | 세션 내용을 Obsidian 복습 노트로 정리 |
| `vault-commit-skill` | Obsidian 볼트 커밋·푸시 |

## 포함된 커스텀 에이전트 (`agents/`)
`~/.claude/agents` 는 이 레포의 `agents/` 를 가리키는 심볼릭 링크다.

| 에이전트 | 설명 |
|---|---|
| `code-reviewer` | 시니어 백엔드 관점 정확성·Clean Code·Clean Architecture 리뷰 (읽기 전용) |
| `spring-java-reviewer` | Spring Boot + Java 관례 리뷰, `code-reviewer` 다음에 실행 |
| `note-writer` | `/note` 스킬이 넘긴 브리프로 복습 노트 초안 작성 (백그라운드) |

## 페르소나 메뉴 (SessionStart 훅)
세션 시작 시 "어떤 개발자로 답할까요?" 메뉴를 띄우고, 고른 페르소나 지침을 세션 내내 적용한다.

| 파일 | 역할 |
|---|---|
| `hooks/persona-menu.sh` | `personas.md` 의 `## 제목` 으로 번호 메뉴 생성 + 페르소나 전문을 컨텍스트로 주입 (`jq` 필요) |
| `personas.md` | 페르소나 목록. `## 이름` 아래 본문이 채택 시 적용되는 지침 |

`~/.claude/hooks`, `~/.claude/personas.md` 는 이 레포를 가리키는 심볼릭 링크다.
`~/.claude/settings.json` 의 `hooks` 에 아래를 등록한다:

```json
"SessionStart": [
  { "hooks": [ { "type": "command", "command": "bash ~/.claude/hooks/persona-menu.sh" } ] }
]
```

## 새 Mac에서 복원
```bash
git clone https://github.com/<github-id>/claude-skills ~/.claude/skills
cd ~/.claude/skills && cp config.example.env config.local.env   # 개인 값 채우기
ln -s skills/agents ~/.claude/agents                              # 에이전트 연결
ln -s skills/hooks ~/.claude/hooks                                # 페르소나 훅 연결
ln -s skills/personas.md ~/.claude/personas.md                    # 페르소나 목록 연결
# 그다음 settings.json 에 SessionStart 훅 등록 (위 '페르소나 메뉴' 참고)

# 오픈소스 스킬 재설치 (git 에는 포함하지 않음)
npx skills add anthropics/skills --skill canvas-design -g -y
npx skills add anthropics/skills --skill frontend-design -g -y
npx skills add vercel-labs/skills --skill find-skills -g -y
npx skills add https://github.com/cloudflare/security-audit-skill --skill security-audit -g -y

# notion 스킬용 토큰 (Notion Developer portal → Internal connection → API token)
# 값을 명령어에 쓰지 말고 프롬프트로 입력
security add-generic-password -a "$USER" -s notion-token -w
```

`synced/` 스킬은 claude.ai 계정으로 로그인하면 자동으로 다시 받아진다.

## 규칙
- 개인 값(경로·이메일·노션 id·이름)은 `config.local.env`에만 둔다 (git 제외). 스킬 파일에는 `$VAR` 이름만 쓴다.
- 토큰·비밀번호 등 비밀 값은 절대 스킬 파일에 쓰지 않는다 (키체인 또는 환경변수).
