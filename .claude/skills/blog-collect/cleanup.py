#!/usr/bin/env python3
"""로컬 작업 데이터 정리 — 달별로 옮기고, 달이 끝나고 한 달이 지나면 지운다 (D113).

blog-collect가 매번 맨 처음에 돌린다 (하루 2번 — 따로 기억할 필요 없음).

1. 중단 파일: <폴더>/dropped/ 최상위의 파일·폴더 → <폴더>/dropped/YYYY-MM/ (파일 수정 시각의 달)
2. candidates·topics·sns 최상위의 날짜 파일(YYYY-MM-DD…)은 14일이 지나면 YYYY-MM/ 로
   (blog-topic 이월 최근 5 업무일·blog-collect 중복 확인이 최상위만 읽어서 넉넉히. existing_posts.* 등 날짜 없는 파일은 그대로)
3. 지우기: 이름이 YYYY-MM인 달 폴더 중 그 달 + 2개월의 1일이 지난 것 (예: 2026-11 → 2027-01-01부터)
   - 지우기 전에 그 안의 발행 완료·중단 카드를 글 목록 records/posts.jsonl에 넣는다 (blog-publish/records.py)
   - 목록 넣기에 실패하면 그 달은 지우지 않는다
지우지 않는 것: 진행 중 파일(최상위), reports/, topics/existing_posts.*, records/, 공유 드라이브 사본

사용법:
  python3 -I cleanup.py --root .                 # 할 일만 출력 (아무것도 바꾸지 않음)
  python3 -I cleanup.py --root . --apply         # 실제로 옮기고 지운다
  python3 -I cleanup.py --root . --today 2027-01-02   # 날짜를 바꿔 시험
"""
import argparse
import importlib.util
import re
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
# done/·dropped/ 달 폴더가 생기는 곳 (after_publish.py·중단 처리와 같은 목록)
CARD_DIRS = ["briefs", "research", "research/sources", "outlines", "drafts", "factcheck", "publish"]
# 날짜 이름 파일을 달 폴더로 옮기는 곳 (BlogAgent.md 「주제 카드의 상태와 정리」)
DATED_DIRS = ["candidates", "topics", "sns"]
MOVE_AFTER_DAYS = 14
MONTH = re.compile(r"^\d{4}-\d{2}$")
DATED = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


def records():
    spec = importlib.util.spec_from_file_location("blog_records", HERE.parent / "blog-publish" / "records.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def delete_from(month):
    """달 폴더 YYYY-MM을 지워도 되는 첫날 = 그 달 + 2개월의 1일"""
    y, m = map(int, month.split("-"))
    m += 2
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return date(y, m, 1)


def size(p):
    p = Path(p)
    return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def plan(root, today):
    moves, deletes = [], []
    # 1. 중단 → dropped/YYYY-MM/
    for d in CARD_DIRS:
        dd = root / d / "dropped"
        if not dd.is_dir():
            continue
        for p in sorted(dd.iterdir()):
            if p.name.startswith(".") or (p.is_dir() and MONTH.match(p.name)):
                continue
            month = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m")
            moves.append((p, dd / month / p.name))
    # 2. 날짜 파일 → YYYY-MM/
    for d in DATED_DIRS:
        dd = root / d
        if not dd.is_dir():
            continue
        for p in sorted(dd.iterdir()):
            m = DATED.match(p.name)
            if not p.is_file() or not m:
                continue
            day = date(int(m[1]), int(m[2]), int(m[3]))
            if (today - day).days > MOVE_AFTER_DAYS:
                moves.append((p, dd / f"{m[1]}-{m[2]}" / p.name))
    # 3. 지울 달 폴더
    homes = [root / d / "done" for d in CARD_DIRS] + [root / d / "dropped" for d in CARD_DIRS] + [root / d for d in DATED_DIRS]
    for h in homes:
        if not h.is_dir():
            continue
        for p in sorted(h.iterdir()):
            if p.is_dir() and MONTH.match(p.name) and today >= delete_from(p.name):
                deletes.append(p)
    # 옮길 곳이 이미 지울 달이면 옮기지 않고 바로 지울 대상에 (예: 오래 쉰 뒤)
    out_moves = []
    for src, dst in moves:
        if today >= delete_from(dst.parent.name):
            deletes.append(src)
        else:
            out_moves.append((src, dst))
    return out_moves, deletes


def harvest(root, deletes, rec, apply):
    """지울 것 안의 카드를 글 목록에 — 실패한 달은 지우지 않는다"""
    blocked, n = set(), 0
    for p in deletes:
        if not (p.is_relative_to(root / "briefs")):
            continue
        cards = [p] if p.is_file() else sorted(p.glob("*.md"))
        for c in cards:
            if c.suffix != ".md":
                continue
            try:
                st = rec.front(c.read_text()).get("status", "")
                row = rec.row_from_dropped(c) if ("dropped" in c.parts or st.startswith("중단")) else rec.row_from_published(c)
                if apply:
                    rec.upsert(root, row)
                n += 1
            except Exception as e:
                print(f"⚠ 글 목록 넣기 실패 {c.relative_to(root)}: {e} — 이 달은 지우지 않는다")
                blocked.add(p.name if p.is_dir() else p.parent.name)
    return blocked, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--today")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    today = date.fromisoformat(a.today) if a.today else date.today()
    moves, deletes = plan(root, today)
    blocked, n = harvest(root, deletes, records(), a.apply)
    deletes = [p for p in deletes if not ((p.name if p.is_dir() else p.parent.name) in blocked)]

    verb = "" if a.apply else "(할 일 — --apply 전) "
    for src, dst in moves:
        print(f"{verb}옮김: {src.relative_to(root)} → {dst.relative_to(root)}")
        if a.apply:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
    total = 0
    for p in deletes:
        s = size(p)
        total += s
        print(f"{verb}지움: {p.relative_to(root)} ({s / 1e6:.2f}MB)")
        if a.apply:
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    if n:
        print(f"{verb}글 목록(records/posts.jsonl)에 {n}건")
    if not moves and not deletes:
        print("정리할 것 없음 (D113)")
    elif deletes:
        print(f"{verb}지운 용량 {total / 1e6:.2f}MB")


if __name__ == "__main__":
    main()
