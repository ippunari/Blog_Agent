#!/usr/bin/env python3
"""글 목록 records/posts.jsonl — 로컬 작업 파일을 지운 뒤에도 남기는 한 줄 기록 (D113).

Ghost에 없는 정보만: 키워드(측정·1키워드1글)·경로·글 종류·축(월간 개선안)·갱신 조건·【年版】(개편)·SNS 게시 주소(측정),
중단한 주제와 이유(같은 주제 재추천 막기). 글 1편 1줄, slug로 덮어쓴다. 로컬에만 둔다 (git ✕, D42).

쓰는 곳: after_publish.py (발행 때) / blog-collect cleanup.py (달 폴더를 지우기 직전, sns 갱신·빠진 글 보충)

사용법 (확인용):
  python3 -I records.py --root . --show
  python3 -I records.py --root . --add briefs/done/2026-11/<slug>.md     # 손으로 한 줄 넣기·갱신
"""
import argparse
import json
import re
from pathlib import Path

REL = Path("records") / "posts.jsonl"


def front(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    out = {}
    if m:
        for ln in m.group(1).splitlines():
            k, sep, v = ln.partition(":")
            if sep and re.match(r"^[a-z_]+$", k.strip()):
                out[k.strip()] = v.strip()
    return out


def _split(v):
    v = (v or "").strip()
    return [] if v in ("", "-") else [s.strip() for s in v.split(" / ") if s.strip()]


def _section(text, name):
    m = re.search(rf"^## {re.escape(name)}[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        return []
    return [ln[2:].strip() for ln in m.group(1).splitlines()
            if ln.startswith("- ") and ln[2:].strip() not in ("-", "- -")]


def _sibling(card_path, folder, suffix):
    """카드와 같은 달(done/YYYY-MM 또는 dropped/YYYY-MM)·같은 slug의 다른 폴더 파일 — 없으면 최상위"""
    card_path = Path(card_path).resolve()
    slug = card_path.stem
    parts = card_path.parts
    i = len(parts) - 1 - parts[::-1].index("briefs")      # …/briefs/<sub…>/<slug>.md
    root, sub = Path(*parts[:i]), Path(*parts[i + 1:-1]) if i + 1 < len(parts) - 1 else Path()
    for cand in (root / folder / sub / f"{slug}{suffix}", root / folder / f"{slug}{suffix}"):
        if cand.exists():
            return cand
    return None


def row_from_published(card_path):
    card_path = Path(card_path)
    slug = card_path.stem
    c = front(card_path.read_text())
    outline = _sibling(card_path, "outlines", ".md")
    draft = _sibling(card_path, "drafts", ".md")
    pub = _sibling(card_path, "publish", "")
    o, otext = {}, ""
    if outline:
        otext = outline.read_text()
        o = front(otext)
    title = ""
    if draft:
        m = re.search(r"^# (.+)$", draft.read_text(), re.M)
        title = m.group(1).strip() if m else ""
    if not title:
        m = re.search(r"^- 가제목:\s*(.+)$", card_path.read_text(), re.M)
        title = m.group(1).strip() if m else ""
    sns = {}
    rec = (pub / "sns_posted.json") if pub else None
    if rec and rec.exists():
        try:
            for k, v in json.loads(rec.read_text()).items():
                if isinstance(v, dict) and not v.get("error"):
                    sns[k] = {"url": v.get("url") or v.get("id") or "", "posted_at": v.get("posted_at", ""),
                              "account": v.get("account", "")}
        except json.JSONDecodeError:
            pass
    return {
        "slug": slug, "status": "발행 완료", "title": title, "url": c.get("url", ""),
        "published_at": c.get("published_at", ""), "route": c.get("route", ""), "type": c.get("type", ""),
        "axis": c.get("axis", ""), "kind": c.get("kind", ""),
        "main_keyword": o.get("main_keyword", ""), "sub_keywords": _split(o.get("sub_keywords")),
        "event_keywords": _split(o.get("event_keywords")),
        "update_conditions": _section(otext, "갱신 조건"),
        "yearly": bool(re.search(r"【[^】]*年版】", title)),
        "sns": sns,
    }


def row_from_dropped(card_path):
    card_path = Path(card_path)
    text = card_path.read_text()
    c = front(text)
    m = re.search(r"^- 가제목:\s*(.+)$", text, re.M)
    reason = c.get("dropped_reason") or c.get("reason") or ""
    if not reason:
        m2 = re.search(r"^status:\s*중단\s*[（(](.+?)[)）]", text, re.M) or re.search(r"^- (?:중단 )?이유:\s*(.+)$", text, re.M)
        reason = m2.group(1).strip() if m2 else ""
    return {"slug": card_path.stem, "status": "중단", "title": m.group(1).strip() if m else "",
            "route": c.get("route", ""), "type": c.get("type", ""), "axis": c.get("axis", ""),
            "main_keyword": "", "reason": reason,
            "dropped_at": c.get("dropped_at", "") or card_path.parent.name}


def load(root):
    p = Path(root) / REL
    rows = {}
    if p.exists():
        for ln in p.read_text().splitlines():
            if ln.strip():
                r = json.loads(ln)
                rows[r["slug"]] = r
    return rows


def upsert(root, row):
    """slug로 덮어쓴다. 새 줄의 빈 값이 예전 값을 지우지 않게 합친다 (sns는 플랫폼별로 합침)"""
    p = Path(root) / REL
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = load(root)
    old = rows.get(row["slug"], {})
    merged = dict(old)
    for k, v in row.items():
        if k == "sns":
            merged["sns"] = {**old.get("sns", {}), **v}
        elif v not in ("", [], None) or k not in old:
            merged[k] = v
    rows[row["slug"]] = merged
    tmp = p.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()))
    tmp.replace(p)
    return merged


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--add")
    a = ap.parse_args()
    if a.add:
        card = Path(a.add)
        st = front(card.read_text()).get("status", "")
        r = upsert(a.root, row_from_dropped(card) if st.startswith("중단") else row_from_published(card))
        print(json.dumps(r, ensure_ascii=False, indent=1))
    if a.show:
        for r in load(a.root).values():
            print(f"{r['slug']} | {r['status']} | {r.get('title', '')} | {r.get('url', '') or r.get('reason', '')}")


if __name__ == "__main__":
    main()
