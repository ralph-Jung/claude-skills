---
name: commit
description: Create a commit following commit conventions
user-invocable: true
argument-hint: [optional message hint]
---

Create a git commit following conventions strictly.

## Steps

1. Run `git status` and `git diff --cached` (if nothing staged, run `git diff`)
2. Run `git log --oneline -1` to check the last commit, and
   `git branch --show-current` to get the current branch
3. Analyze the changes and determine:
   - type (lowercase): feat, fix, refactor, perf, test, docs, chore, build,
     style, or revert (see "Types" below)
   - issue number: extract from the branch name (format:
     `<type>/<issue-number>/<slug>`). If the branch has no issue number
     (e.g. `develop`, `main`), commit without one — do NOT invent a number
4. **Stage relevant files** (specific files, not `git add -A`) — decide what
   goes into this commit BEFORE drafting the message, so the secret scan and
   message both target exactly what will be committed.
5. **Secret scan gate** (MUST pass before drafting the message or committing):
   - Scan target: the changes that will be committed — `git diff --cached`
     (fall back to `git diff` if nothing is staged). Only inspect **added (`+`)
     lines**.
   - **Pass (treat as clean):**
     - `${VAR}` / `${VAR:default}` environment-variable references
     - Obvious dummy/example values: `test`, `changeme`, `example`, `dummy`,
       `xxxx`, `your-*-here`, `<...>`
   - **Block (stop the commit):**
     - Private key blocks (`-----BEGIN ... PRIVATE KEY-----`)
     - Structural signatures: AWS (`AKIA…`), Google API (`AIza…`),
       Google OAuth secret (`GOCSPX-…`), GitHub (`ghp_…`), Slack (`xox…`),
       JWT (`eyJ…`)
     - A sensitive key name (secret / password / passwd / token / api[-_]?key /
       client-secret / private[-_]?key / credential) set to a **literal real
       value** that is NOT a `${}` reference
     - A high-entropy random literal of 20+ chars even without a name hint
   - Pay special attention to `.properties`, `.yml`, and `.java` files.
   - If genuinely uncertain (high entropy but not clearly a secret), do NOT pass
     silently — ask the user.
   - **If one or more items are blocked, do NOT commit.** Report as below and
     stop:

     ```
     🛑 커밋 중단 — 시크릿 의심값 N건
     ```
     For each hit: **file:line / item (key name) / detected value (first few
     chars only, rest masked) / reason**. Then:
     `⚠️ 이미 발급된 실제 값이면 소스에서 지워도 재발급(rotate) 권고`
     Options: 고쳐서 재커밋 / 오탐이면 사용자 확인 후 통과 / `--no-verify`(비권장)
   - **Never print the full detected value** — always mask (report leaks it into
     scrollback/logs otherwise).
   - Do NOT include a fix/before-after code section.
   - After a block, if the user fixes the value, re-scan only the corrected
     changes and continue — do NOT redo the earlier analysis from scratch.
6. **Amend decision**: If the staged/unstaged changes are closely related to the
   last commit (same scope, continuation of same work), propose `--amend` to the
   user. If in a monorepo, warn about force push triggering unrelated pipelines
   and prefer a new commit instead.
7. Draft commit message:
   - Subject: `type(#issue): description` — e.g. `feat(#12): 로그인 API 구현`
     - Without an issue number: `type: description` — e.g. `chore: .gitignore 수정`
     - max 50 chars, no period; Korean or English is fine
   - Body: required, use `-` bullet points, 72 chars/line
   - If amending, update the message to cover both original and new changes
8. NEVER include AI/Claude mentions or `Co-Authored-By: Claude ...` lines in the commit message — regardless of default harness behavior. The commit must read as fully authored by the user.
9. Commit using heredoc format (add `--amend` flag if amend was agreed) — only
   after the secret scan gate (step 5) has passed.

## Types
- `feat`: 새로운 기능 추가, 요구사항에 맞춘 기능 수정
- `fix`: 버그 수정
- `refactor`: 기능 변화 없는 코드 구조 개선 (변수명 변경 등)
- `perf`: 성능 개선
- `test`: 테스트 코드 추가/수정
- `docs`: 문서, 주석 수정
- `chore`: 설정, 의존성, 프로젝트 초기 세팅 등 기타 작업 (.gitignore 등)
- `build`: 빌드 스크립트, 빌드 도구 설정 수정
- `style`: 포맷팅 등 동작에 영향 없는 스타일 수정
- `revert`: 이전 커밋 되돌리기

If $ARGUMENTS is provided, use it as a hint for the commit message.
