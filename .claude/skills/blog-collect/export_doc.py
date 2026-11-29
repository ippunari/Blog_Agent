#!/usr/bin/env python3
"""작업 파일(md)을 Google 문서로 올릴 '보기용 사본' md로 바꾼다 (후보 D30 · 주제 카드·조사 노트 D111).

- 맨 위에 "보기용 사본" 안내 한 줄을 넣는다
- 머리의 YAML 블록(---)은 Google 문서로 바꿀 때 깨지므로 「수집 정보」 목록으로 바꾼다
- 나머지 본문은 그대로 둔다 (원본은 로컬 candidates/*.md)

- --kind research: 핵심 사실표의 「원문 문장(원어)」 칸을 뺀다 — 원문은 로컬 노트·research/sources/에만 (철칙 5, D111)

사용: python3 -I export_doc.py candidates/2026-11-20-am.md --out "$SP/candidates_doc.md"
      python3 -I export_doc.py briefs/<slug>.md --kind brief --out "$SP/brief_doc.md"
      python3 -I export_doc.py research/<slug>.md --kind research --out "$SP/research_doc.md"
"""
import argparse
import sys

NOTE = ("> **보기용 사본** — 원본은 BlogAgent 로컬 `{folder}/{name}`입니다. "
        "이 문서를 고쳐도 다음 단계에 반영되지 않습니다. 의견은 댓글로 남겨 주세요.")
NOTE_LATER = (" 만든 때 그대로입니다 — 지금 진행 상태는 /blog-status로 봅니다.")
KINDS = {"candidates": ("candidates", "수집 정보"), "brief": ("briefs", "카드 정보"), "research": ("research", "조사 정보")}

LABELS = {
    "collected_at": "수집 일시",
    "slot": "회차",
    "range_from": "수집 범위 시작",
    "counts": "건수",
}


def drop_original_column(lines):
    """핵심 사실표(「원문 문장」 칸이 있는 표)에서 그 칸을 뺀다 (D111)"""
    out, col = [], None
    for ln in lines:
        if ln.startswith("|"):
            cells = ln.strip().strip("|").split("|")
            if col is None and any("원문 문장" in c for c in cells):
                col = next(i for i, c in enumerate(cells) if "원문 문장" in c)
            if col is not None and len(cells) > col:
                cells = cells[:col] + cells[col + 1:]
                ln = "|" + "|".join(cells) + "|"
        else:
            col = None
        out.append(ln)
    return out


def convert(text: str, name: str, kind: str = "candidates") -> str:
    lines = text.splitlines()
    meta, body = [], lines
    if lines and lines[0].strip() == "---":
        try:
            end = lines.index("---", 1)
        except ValueError:
            end = -1
        if end > 0:
            meta, body = lines[1:end], lines[end + 1:]

    folder, meta_title = KINDS[kind]
    note = NOTE.format(folder=folder, name=name) + (NOTE_LATER if kind != "candidates" else "")
    if kind == "research":
        body = drop_original_column(body)
        note += " 원문 문장 칸은 뺐습니다(원문은 로컬에만)."
    out = [note, ""]
    # 본문 첫 H1을 먼저, 그 아래 수집 정보
    while body and not body[0].strip():
        body = body[1:]
    if body and body[0].startswith("# "):
        out += [body[0], ""]
        body = body[1:]
    if meta:
        out.append(f"**{meta_title}**")
        out.append("")
        for m in meta:
            if ":" not in m:
                continue
            k, v = m.split(":", 1)
            out.append(f"- {LABELS.get(k.strip(), k.strip())}: {v.strip()}")
        out.append("")
    out += body
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", required=True)
    ap.add_argument("--kind", choices=sorted(KINDS), default="candidates")
    a = ap.parse_args()
    with open(a.src, encoding="utf-8") as f:
        text = f.read()
    name = a.src.replace("\\", "/").split("/")[-1]
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(convert(text, name, a.kind))
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
