---
name: natural-ja
description: 자연스러운 일본어로 쓰고 고치기. 일본 독자를 위한 글(블로그·SNS·뉴스레터·메일·문서)을 쓰거나 다듬을 때, 「번역문 같다」「어색하다」「자연스럽게 고쳐」 요청 때 쓴다. 번역문 꼴·경고문 꼴·이야기처럼 잇기·처음 듣는 말 풀기·같은 말 몰림을 가이드·예문·점검 스크립트(check_ja.py)·편집자 검토(review.md)로 본다. 프로젝트별 표기·허용 말은 natural-ja.local.md.
---

# natural-ja — 자연스러운 일본어

일본 사람이 처음 읽어도 막히지 않는 글을 쓴다. 맞는 내용인데 읽히지 않는 글 — 원문을 한 문장씩 옮겨 이어 붙인 글 — 을 만들지 않는다.

## 파일
| 파일 | 내용 |
|---|---|
| [guide.md](guide.md) | 규칙 (0 자연스러움이 먼저와 예외 · 1 번역문 · 2 경고 · 3 잇기 · 4 처음 듣는 말 · 5 무엇이·누가 · 6 쉬운 말 · 7 검색어·나열·이름 · 8 AI 문투 · 9 리듬·몰림 · 10 짧은 소개문) |
| [examples.md](examples.md) | ✕ → ○ 예문 (사람이 확인한 문장) |
| [check_ja.py](check_ja.py) | 기계 점검 — 경고만, 종료 코드 0 |
| [review.md](review.md) | 일본어 편집자 검토 지시 (서브 에이전트에게 넘김) |

## 순서
1. **쓰기 전**: `guide.md`와 `examples.md`를 읽는다. 원문(영어든 공식 일본어 페이지든)은 화면·기능 이름과 사실의 뜻만 가져오고 문장은 새로 쓴다
2. **다 쓴 뒤**: `python3 -I <이 폴더>/check_ja.py <글 파일>` — 프로젝트 루트에 `natural-ja.local.md`가 있으면 자동으로 읽는다(`--local`로 지정 가능). 경고는 다시 볼 곳이지 정답이 아니다 — 자연스러우면 그대로 두고 이유를 남긴다
3. **검토**: 긴 글이면 `review.md`를 서브 에이전트에게 넘겨 문단별로 읽게 한다. 돌아온 표에서 사실의 뜻이 바뀌는 고친 안은 버린다
4. 같은 지적이 되풀이되면 `guide.md`·`examples.md`·`check_ja.py`에 더하자고 사람에게 제안한다

## 프로젝트 설정 `natural-ja.local.md` (프로젝트 루트, 선택)
```
## 허용
- 바꾸지 않을 말 (검색어·제품 이름 등 — 점검에서 뺀다)
## 바꿀 표기
- 所有者 → 管理者 (이 프로젝트의 독자용 표기)
## 참고
- 용어집: rules/glossary.md
- 목소리: rules/voice.md (끝맺음 금지 등 프로젝트 규칙)
```
프로젝트 규칙과 이 가이드가 부딪치면 프로젝트 규칙을 따르고, 사람에게 알린다.

## 다른 스킬·코드에서 쓰기
```python
import sys; sys.path.insert(0, "<이 폴더>")
import check_ja
check_ja.check_text(text, local="natural-ja.local.md")   # [(줄, "strong"|"warn", 메시지)]
check_ja.check_sentence(s)                              # [(수준, 메시지)]
check_ja.meta_shape(meta)                               # 짧은 소개문 모양 [메시지]
```
