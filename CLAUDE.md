# gdg-gills 작업 규칙

## 이슈
- 제목 앞에 `[GLS-NNN]` 키가 붙는다. 이슈를 열면 `.github/workflows/issue-key.yml`이 기존 최댓값 + 1로 붙이므로 직접 쓰지 않는다.
- 본문은 `배경` / `목적` / `완료 조건`(체크리스트) 세 절이다.

## 커밋
- [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): 요약`. type은 `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `ci`.

## PR
- 제목: `[GLS-NNN] type(scope): 요약`. 연결된 이슈의 키를 쓴다.
- 본문은 `바꾼 것` / `왜` / `검증`(체크리스트) 세 절이고 끝에 `Closes #<이슈 번호>`를 둔다.
- 본문 하단에 에이전트 생성 표기를 넣지 않는다.
