# natural-ja 프로젝트 설정 — Blog_Agent (ATATAKAI Digital 블로그)

> `.claude/skills/natural-ja/`가 읽는다. 블로그 글의 목소리·글 뼈대는 rules/voice-hikari.md, 용어는 rules/glossary.md가 원본.

## 허용
- HowtoAI (사이트 분류 이름)
- ヒカリちゃん (필자 이름)

## 바꿀 표기
- 所有者 → 管理者 (Claude 등 서비스의 owner·admin — 독자용 표기, 2026-11-29 사용자 결정. 역할 차이가 할 일을 바꿀 때만 나눈다)
- パソコン用のClaude Desktop → Claude Desktop (말이 겹침)

## 참고
- 용어집: rules/glossary.md, .claude/skills/blog-draft/glossary_site.json
- 목소리: rules/voice-hikari.md — 「〜ね」「〜ですよ」 끝맺음 금지, 「〜てください」 문단당 2번
- 검색어: 글 머리 `main_keyword`·`sub_keywords` — 낱말은 바꾸지 않는다(띄어 쓴 모양은 제목·H2만)
- 앱 설치는 「インストール」 기본, 「入れる」는 가끔 (2026-11-29 사용자 결정)
