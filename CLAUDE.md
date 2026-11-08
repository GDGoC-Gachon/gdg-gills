# gdg-gills 작업 규칙

## 공통
- 이슈, PR, 커밋, 코멘트, 문서 어디에도 em-dash(U+2014)와 가운뎃점(U+00B7)을 쓰지 않는다. 쉼표나 "와/과"로 대신한다.

## 이슈
- 제목 앞에 `[GLS-NNN]` 키가 붙는다. 이슈를 열면 `.github/workflows/issue-key.yml`이 기존 최댓값 + 1로 붙이므로 직접 쓰지 않는다.
- 이슈 하나는 목적 하나만 다룬다. 목적이 둘이면 이슈를 나눈다.
- 본문은 `배경` / `목적` / `완료 조건`(체크리스트) 세 절이다.

## 커밋
- [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): 요약`. type은 `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `ci`.

## PR
- 제목: `[GLS-NNN] type(scope): 요약`. 연결된 이슈의 키를 쓰고, 요약은 동사구로 쓴다. 예: `[GLS-003] feat(adapters): Claude, Codex 어댑터를 추가한다`
- 연결된 이슈의 범위를 넘는 변경을 넣지 않는다. 범위 밖 작업은 새 이슈로 연다.
- 본문은 `바꾼 것` / `왜` / `검증`(체크리스트) 세 절이고 끝에 `Closes #<이슈 번호>`를 둔다.
- 본문 하단에 에이전트 생성 표기를 넣지 않는다.
- 코드 리뷰를 반영한 내용은 본문에 넣지 않고 PR 코멘트로 단다.
