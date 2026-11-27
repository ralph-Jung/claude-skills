---
name: create-issue
description: Create a GitHub issue following conventions
user-invocable: true
argument-hint: [optional issue title hint]
---

Create a GitHub issue following conventions strictly.

## Steps

1. Run `gh repo view --json nameWithOwner` to confirm the current repo
2. Run `gh label list` to see available labels
3. Ask the user for the following if not already clear from $ARGUMENTS or context:
   - **Type**: feat, fix, refactor, perf, test, docs, chore, build, style
   - **Title**: short description, no period (e.g. "로그인 API 구현")
   - **Description**: what needs to be done and why (can be inferred from context)
   - **Labels**: choose from available labels (e.g. enhancement, bug, documentation)
4. Draft the issue body using the template for the type (see "Body templates")
5. Show the draft to the user and confirm before creating
6. Create the issue with `gh issue create` using a HEREDOC for the body
7. Print the issue URL and issue number when done

## Naming conventions
- Issue title format: `[Type] 설명` — type capitalized (first letter only)
  - e.g. `[Feat] 로그인 API 구현`, `[Fix] 로그인 시 500 에러 수정`,
    `[Refactor] 회원 서비스 구조 개선`
- This title is reused as-is for the PR title, so keep it accurate

## Body templates

### feat (also perf, test, docs, chore, build, style)
```
## 📌 작업 내용
<구현/작업할 기능 설명>

## ✅ 할 일
- [ ] task 1
- [ ] task 2

## 📎 참고 사항
<optional: 제약 조건, 관련 이슈, 참고 자료>
```

### fix
```
## 🐞 발생한 오류
<어떤 상황에서 어떤 오류가 발생하는지, 에러 메시지>

## 🔍 발생 원인
<파악된 원인, 모르면 "조사 필요">

## 🛠 해결 방안
<해결 계획>

## ✅ 결과
<기대 결과 / 해결 후 확인 방법>
```

### refactor
```
## 📌 리팩토링 대상
<리팩토링이 필요한 부분>

## 🤔 리팩토링 이유
<현재 구조의 문제점 — 변경 전과 후를 비교>

## ✅ 리팩토링 결과
<변경할 내용 / 기대 효과>
```

If $ARGUMENTS is provided, use it as a hint for the issue title or description.
