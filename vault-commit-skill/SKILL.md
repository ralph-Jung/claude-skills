---
name: vault-commit-skill
description: Obsidian 볼트의 노트 변경분을 커밋하고 GitHub에 푸시한다. "볼트 올려줘 / 노트 깃허브에 올려줘 / vault 커밋" 같은 요청에 쓴다. 볼트 경로·저장소 여부는 이미 확정돼 있으니 재탐색하지 않는다.
user-invocable: true
---

Obsidian 볼트의 노트 변경분을 한 번에 커밋·푸시한다. **볼트 위치·git 저장소 여부·원격 존재는 이미 확정된 사실이므로 절대 재확인하지 않는다.**

## 고정 사실 (재탐색 금지 — 토큰 낭비)
- 볼트 = git 저장소 = `$VAULT_PATH` — 값은 `~/.claude/skills/config.local.env`에서 읽는다 (Read 툴). 파일이 없으면 사용자에게 `config.example.env`를 복사해 채우라고 안내하고 멈춘다.
- 아래 명령의 `$VAULT_PATH`, `$GIT_EMAIL`은 설정 파일의 실제 값으로 치환해서 실행한다.
- 모든 git 명령은 `git -C $VAULT_PATH ...` 로 실행한다 (cd 하지 않음 → 권한 프롬프트 회피).
- 원격 `origin` + 현재 브랜치로 푸시한다.
- **Obsidian Git 플러그인은 작동하지 않는다. 이 저장소는 수동 푸시만 한다.** → 다른 곳에서 커밋이 끼어들지 않으므로 `pull --rebase` 같은 동기화 불필요. 바로 커밋·푸시.

## 기여 그래프 / 저작자 (중요 — "Claude가 썼다"고 안 뜨게)
- 커밋 메시지에 **`Co-Authored-By:`(특히 Claude/AI), `🤖 Generated with Claude Code`, 그 외 어떤 AI·도구 서명·푸터도 절대 넣지 않는다.** 이게 있으면 GitHub 커밋에 Claude가 공동저작자로 표시되거나 기여로 잡힌다.
- 커밋 저작자(author)는 **이 저장소에 설정된 사용자 git 신원(user.name/user.email)을 그대로** 쓴다. `--author` 로 다른 값을 넣지 않는다. GitHub 기여(잔디)는 커밋 author 이메일이 사용자 GitHub 계정 이메일과 일치할 때만 사용자 기여로 집계되므로, author 를 사람으로 유지하는 것만으로 충분하다.
- (안전 점검) 커밋 전에 author 이메일이 사용자 GitHub 이메일과 맞는지 확인한다:
  ```
  git -C $VAULT_PATH config user.email
  ```
  결과가 설정의 `$GIT_EMAIL`과 다르면 임의로 바꾸지 말고 사용자에게 알린다 (다르면 기여로 안 잡힐 수 있음).

## 단계

1. 변경 확인:
   ```
   git -C $VAULT_PATH status --short
   ```
   변경이 없으면 "올릴 변경 없음"이라 알리고 **종료**한다.

2. 스테이징 (볼트 내용은 전부 사용자 노트이므로 전체):
   ```
   git -C $VAULT_PATH add -A
   ```

3. 커밋 메시지 초안 — **`/commit-skills` 컨벤션을 착안**한다:
   - 변경 목록: `git -C $VAULT_PATH diff --cached --name-status`
   - 제목: `DOCS(note): <설명>` — 최대 50자, 명령형, 마침표 없음. (노트 저장소라 TYPE 은 사실상 항상 `DOCS`, scope 는 `note`)
   - 설명은 변경 파일에서: `A`=추가, `M`=수정, `D`=삭제. 파일명은 경로·`.md` 떼고 슬러그만. README 변경은 "README 인덱스"로.
     예) `DOCS(note): add java-basics, update persistence`
   - 본문: 변경 파일이 2개를 넘으면 `-` 불릿으로 파일별 한 줄(72자 이내).
   - 위 "기여 그래프 / 저작자" 규칙을 지킨다 (AI 서명·푸터 금지).

4. 시크릿 가벼운 점검 — staged diff 의 추가(`+`) 라인만:
   ```
   git -C $VAULT_PATH diff --cached | grep -E "^\+" | grep -Ei "GOCSPX-|AKIA|AIza|ghp_|xox[bap]-|-----BEGIN [A-Z ]*PRIVATE KEY-----"
   ```
   걸리면 커밋 중단하고 파일·값 앞 몇 글자만 마스킹해 알린 뒤 물어본다(전체 값 출력 금지). `${VAR}`·예시/더미 값은 통과.

5. 커밋 (heredoc). 메시지에 AI 서명/`Co-Authored-By` 절대 금지:
   ```
   git -C $VAULT_PATH commit -F - <<'EOF'
   DOCS(note): ...
   EOF
   ```

6. 푸시:
   ```
   git -C $VAULT_PATH push
   ```
   거부(non-fast-forward)되면 자동 해결하지 말고 사용자에게 알린다.

7. 보고: 커밋 해시·메시지·푸시 결과를 한 줄로.

## 주의
- **코드 저장소(backend 등)에는 절대 쓰지 않는다.** 오직 위 볼트 경로 전용.
- 커밋 컨벤션 세부는 `/commit-skills` 를 따르되 TYPE 은 노트라 `DOCS` 고정으로 단순화한다.
