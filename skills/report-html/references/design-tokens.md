# 디자인 토큰

템플릿(`assets/template.html`)의 `:root`에 정의한다. 색과 글꼴은 [GDG on Campus 브랜드 가이드](https://goo.gle/on-campus-brand-guide)의 값을 쓴다.

## 색

| 가이드의 이름 | 값 | 쓰는 곳 |
|---|---|---|
| Blue 500 | `#4285F4` | 주 강조색(`--accent`): 밑줄, 왼쪽 막대, 목록 점, 진행 표시 |
| Green 500 | `#34A853` | 사이드바 위 4색 띠 |
| Yellow 600 | `#F9AB00` | 주의 상자의 막대, 4색 띠 |
| Red 500 | `#EA4335` | 4색 띠 |
| Halftone Blue | `#57CAFF` | 어두운 바탕 위 강조: 사이드바의 현재 챕터, 발표 모드 버튼, 다크 테마의 강조색 |
| Pastel Blue | `#C3ECF6` | 핵심 상자 배경, "진행 중" 상태 |
| Pastel Green | `#CCF6C5` | "완료" 상태 |
| Pastel Yellow | `#FFE7A5` | 주의 상자 배경 |
| Off White | `#F0F0F0` | 페이지 배경 |
| Black 02 | `#1E1E1E` | 본문 글자, 사이드바와 코드 배경 |

- 핵심 4색은 흰 바탕에서 글자로 쓰기에 대비가 모자라다(Blue 500은 3.6:1). 그래서 **글자는 Black 02로 쓰고 색은 막대, 밑줄, 배경에만 쓴다.**
- 회색 단계(`--ink-2`, `--ink-3`, `--line`)는 가이드에 없어 Black 02와 Off White 사이에서 골랐다.
- 다크 테마는 배경 Black 02, 글자 Off White, 강조 Halftone Blue다. 파스텔 배경은 같은 색조의 어두운 값으로 바꿨다.

## 글꼴

- 본문: `Google Sans`를 맨 앞에 두고 시스템 글꼴로 이어진다. 파일에 글꼴을 넣지 않으므로 Google Sans가 설치된 기기에서만 적용된다. Google Sans에는 한글이 없어 한글은 항상 기기의 한글 글꼴로 보인다.
- 숫자, 코드, 챕터 번호: `Google Sans Mono`를 맨 앞에 둔 고정폭 글꼴.

## 쓰지 않는 것

로고는 넣지 않는다. 이 스킬로 만드는 문서는 학생 개인이나 팀의 문서이고, 로고가 붙으면 GDG가 낸 문서로 보일 수 있다.

## 바꿀 때

색만 바꿀 거면 `:root`의 토큰만 바꾼다. 컴포넌트 CSS는 전부 토큰을 참조한다. 바꾼 뒤 `assets/example.html`을 다시 빌드하고 `scripts/verify.py`를 돌린다.
