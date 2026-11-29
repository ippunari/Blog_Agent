#!/usr/bin/env python3
"""natural-ja: 자연스러운 일본어 점검 (읽기 전용, 경고만).

guide.md의 규칙 중 기계로 잡을 수 있는 꼴만 본다. 잡힌 곳은 「다시 볼 곳」이지 정답이 아니다 —
자연스러우면 그대로 둔다 (guide.md 0장). 맞는 문장을 고르는 일은 review.md(사람·서브 에이전트)가 한다.

사용법:
  python3 -I check_ja.py <file.md|file.txt> [--local natural-ja.local.md] [--json]
  모듈로: import check_ja; check_ja.check_text(text, local=...) → [(줄, 수준, 메시지)]
          check_ja.meta_shape(text) → [메시지]   (메타 설명·요약처럼 짧은 소개문)
수준: "strong" = 거의 늘 고친다 / "warn" = 다시 본다. 종료 코드는 늘 0
입력: Markdown·글. 머리(---)·코드·제목(#)·표(|)·인용(>)·주석(<!-- -->)·상자 표시(:::)는 건너뛴다.
      「」『』 안(원문 인용·화면 이름·공식 표기)은 고치지 않으므로 검사에서 뺀다.
"""
import argparse
import json
import re
import sys
from pathlib import Path

QUOTE = re.compile(r"「[^「」]*」|『[^『』]*』")
SENT_RE = re.compile(r"[^。！？!?]+[。！？!?]?")
TAG_RE = re.compile(r"\[(S\d+|EXP|OP|\?)\](?:\[(S\d+|EXP|OP|\?)\])*")


def unquote(s):
    return QUOTE.sub("「」", s)


def clean(s):
    """읽는 글자만: 링크·굵은 글씨·목록 기호·[S번호] 같은 표시를 뺀다"""
    s = re.sub(r"<!--.*?-->", "", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", s)
    s = TAG_RE.sub("", s)
    s = re.sub(r"^\s*(-|\*|\d+\.(?!\d))\s+", "", s)
    return s.replace("**", "").strip()


def sentences(line):
    return [x.strip() for x in SENT_RE.findall(line) if x.strip()]


def jlen(s):
    return len(re.sub(r"\s", "", s))


# ── 1문장 규칙: (정규식, 메시지, 수준). 메시지 끝 [§n]은 guide.md 절 ───────────────────────────
S, W = "strong", "warn"
PHRASES = [  # 들어 있으면 (정규식 아님)
    ("と言っても過言では", "AI 문투 「〜と言っても過言では」 [§8]", S), ("が不可欠です", "AI 문투 「〜が不可欠です」 [§8]", S),
    ("が求められます", "AI 문투 「〜が求められます」 — 누가 무엇을 요구하나 [§8]", S), ("多岐にわたる", "AI 문투 「多岐にわたる」 [§8]", S),
    ("徹底解説", "AI 문투 「徹底解説」 [§8]", S), ("いかがでしたか", "AI 문투 「いかがでしたか」 [§8]", S),
    ("について解説します", "글 자체를 말하는 문장 「〜について解説します」 [§8]", S), ("をご紹介します", "「〜をご紹介します」 [§8]", S),
    ("をご紹介していきます", "「〜をご紹介していきます」 [§8]", S), ("見ていきましょう", "「見ていきましょう」 [§8]", S),
    ("成果物", "「成果物」(output 직역) → 「資料」「作ったもの」 [§1]", W),
    ("順次提供", "공지 말투 「順次提供」 → 「順番に使えるようになっています」 [§6]", W),
]
RULES = [
    # §1 번역문 쓰지 않기
    (r"(説明|指摘|予告|発表|報告|言及|推奨)され(て(い)?)?(ました|ます|た|る|ている|ていました)",
     "누가 말했는지 숨긴 수동 「〜と説明されました」 → 「〇〇は〜と説明していました」 [§1]", S),
    (r"が条件(だ|です|と|に|で)", "「〜が条件だ」(require 직역) → 「〜のときだけ影響します」 [§1]", S),
    (r"一般的でない構成|一般的ではない構成", "「一般的でない構成」(uncommon setups) → 「あまり使われない構成」 [§1]", S),
    (r"には[^。]{0,25}(条件|もの)が必要(です|とされ)", "「〜には条件が必要です」(require 직역) → 「〜できるのは〜がそろった場合です」 [§1]", S),
    (r"最初から(使う|使われ|無効|有効|入って)", "default 직역 「最初から〜」 → 「初期設定で〜」 [§6]", S),
    (r"だけに有効|(版|バージョン)に有効|に数えられ(ます|る|ません)|アイコンを持(ち|つ)",
     "번역투 (valid for / count toward / has) → 「〜限り」「〜に含まれます」「アイコンがつき」 [§1]", W),
    (r"化ができ(る|ます|ません|るよう)", "「〜化ができる」 → 「〜にできる」「〜化できる」 [§1]", W),
    (r"人に見せる(もの|ような)|他の人に見せるような", "「人に見せるもの」(something you'd share 직역) — 무엇에 쓰는지로 [§1]", W),
    (r"会話の横に開", "「〜が会話の横に開く」(opens next to 직역) → 「会話の横に表示される」 [§1]", W),
    (r"項目を(追加|置)", "「項目を追加」(add items 직역) — 무엇을 놓나: 화면 이름·실제 모습(「アイコンを出す」) [§1]", W),
    (r"上限に[^。、]{0,4}(届|到達)", "「上限に届く」(hit the limit 직역) — 독자가 겪는 일로(「〜で使える量が減る」) [§1]", W),
    (r"べき(だ|です|である|では)", "「〜べきだ」(should 직역) — 출처의 주장은 이유 문장으로(「〜ほうが便利です」) [§3]", W),
    # §2 경고·조건
    (r"(する|させる|許す|許可する|使う)のは[^。]{0,40}(場合|とき)だけ", "「〜するのは〜場合だけです」(only 직역) → 「〜には〜しないでください」 [§2]", W),
    (r"を[^。]{0,15}できる(アプリ|もの|人|サイト|サービス)にだけ", "꾸밈말 속 「〜を…できる＋명사」 — 누가 하는지 헷갈림 → 조건절 「〜場合だけ」 [§2]", W),
    # §3 이야기처럼 잇기
    (r"(と|とも)(いえ|言え)(ます|るでしょう|そうです)。?$|と言えるでしょう", "해설 맺음 「〜といえます」 — 담담하게 사실로 맺는다 [§3]", W),
    # §5 무엇이·누가·그래서
    (r"見当がつ|イメージ(が(つ|湧)|でき)", "흐린 결과 「見当がつきます」 — 무엇을 알게 되는지 쓴다 [§5]", W),
    (r"頭に入れて|念頭に(置|おい)|意識して(おき|おこ|おく)", "할 일이 없는 권유 「頭に入れておきましょう」 — 겪는 일·할 일로 [§5]", W),
    (r"^(もうひとつ|もう一つ)、", "「もうひとつ、」로 바로 사실에 들어감 → 「もうひとつ気をつけたいのが〜です」 [§5]", W),
    (r"まるで(?![^。]*(よう|みたい))", "사실 문장에 비유 말 「まるで」 — 실제로 그렇다면 뺀다 [§5]", W),
    # §6 쉬운 말·요즘 말
    (r"を行(う|い|っ|わ|え)", "「〜を行う」 → 「〜する」로 쓸 수 있는지 [§6]", W),
    (r"において", "「〜において」 → 「〜で」 [§6]", W),
    (r"(?<!によると)とされています|とされていました", "「〜とされています」 — 누가? 일반 설명이면 사실로 쓰고, 숫자·권고면 그 기관 이름으로 [§6·§11]", W),
    (r"実施|把握|留意", "관청 말투 (実施→行う / 把握→確かめる / 留意→気をつける) [§6]", W),
    (r"ないわけでは(ない|ありません)", "이중 부정 [§6]", W),
    (r"(推奨|要求|期待)されます", "수동태 — 능동으로 [§6]", W),
    (r"させていただ", "경어 과잉 「させていただく」 [§6]", W),
    (r"[一-龯ァ-ヶー」）A-Za-z0-9]は[、「（A-Za-z0-9一-龯ぁ-んァ-ヶ][^。]*?[一-龯ァ-ヶー」）A-Za-z0-9]は[、\s]",
     "「〜は、〜は、」 は가 두 번 — 하나를 「〜が」로 바꾸거나 두 문장으로 [§6]", W),
    (r"のときだけ|のときに限り", "조건은 「〜場合」가 자연스럽다 (「〜場合だけです」) [§6]", W),
    (r"初めの状態|初めは(無効|有効|オフ|オン)|初めから(無効|有効)", "기본값을 흩어 쓴 꼴 「初めの状態」 → 「初期設定」 [§6]", W),
    (r"無効(です|になって|のまま|化)|有効(化|に(する|して|しま|なる|なって|なり|され))|初期設定で(有効|無効)",
     "설정 말투 「有効・無効」 → 독자가 겪는 모습(「オンにするまで使えません」) [§6]", W),
    (r"(の|こと)が基本(です|になります|となります)|(対応|対策|対処)の基本は", "해야 할 일을 「基本」으로 흐림 → 「〜する必要があります」 [§6]", S),
    (r"とよいでしょう|が望ましい(です)?|(?<!が)基本です", "해야 할 일이면 「〜する必要があります」, 선택이면 「〜がおすすめです」 [§6]", W),
    (r"まず(は)?.{0,25}から始め(て(み)?)?ましょう", "상투 결말 「まず〜から始めましょう」 [§8]", S),
    # §7 검색어·나열·이름
    (r"[A-Za-z0-9][A-Za-z0-9.+#-]*[ 　]+[ぁ-んァ-ヶ一-龯]",
     "띄어 쓴 검색 모양(「Claude アーティファクト」)이 문장에 그대로 — 일본어 문장엔 띄어쓰기가 없다. 낱말로 풀어 쓴다 [§7]", W),
    (r"とは何か、[^。]*、[^。]*(を|について)[^。]{0,30}(説明|解説|紹介|まとめ)",
     "질문 꼴과 명사가 섞인 나열 「〜とは何か、〜、〜を説明」 → 같은 꼴로 [§7]", W),
    (r"(アプリ|ソフト(ウェア)?|ブラウザー?|OS)の版|版の番号|版を(確か|調べ|見)", "「版」 — 앱·소프트웨어면 「バージョン」 [§6]", W),
    # §9 리듬
    (r"(?<![こそあどもい])の[^、。「」\s]{1,10}(?<![こそあどもい])の[^、。「」\s]{1,10}(?<![こそあどもい])の", "「の」 3연속 후보 [§9]", W),
    (r"[ぁ-んァ-ヶ一-龯A-Za-z0-9）」]の、[ぁ-んァ-ヶ一-龯A-Za-z「]", "꾸밈말 끝 「〜の、」 — 무엇의 무엇인지 한 번에 읽히게 [§9]", W),
    (r"（\d+(\.\d+)+(以降|以上|以前)?）", "괄호 숫자만 「（6.28899.0以降）」 — 무엇의 숫자인지(「バージョン〜以降」) [§9]", W),
]
RULES = [(re.compile(p), m, lv) for p, m, lv in RULES]

# ── 글 전체 횟수 ──────────────────────────────────────────────────────────────
REPEAT_MAX = {  # 말 → (글당 상한, 어떻게)
    "確かめ": (4, "見る・調べる・聞く・チェックする 등으로 나누거나 문장을 합친다"),
    "確認し": (4, "見る・調べる・聞く 등으로"),
    "する必要があります": (3, "섹션당 1번. 나머지는 「〜してください」나 출처를 주어로"),
    "おすすめします": (2, "「〜がおすすめです」「〜と安心です」로 섞는다"),
    "しましょう": (4, "「〜してください」「〜と安心です」로 섞는다"),
}
REPEAT_RE = {  # 정규식 → (이름, 상한, 어떻게)
    r"(?<![取受仕組])入れ(る|て|た|ら|ます|られ|ない|ず|れ)": ("入れ", 6, "앱·프로그램이면 「インストール」, 나머지는 「追加」「入力」 등 [§9]"),
}
VAGUE_WORDS, VAGUE_MAX = ("多くの", "幅広い", "欠かせません", "必要不可欠", "と考えられます"), 2

# ── §11 해설 글의 목소리 (D114 — 일본 해설 글 5편과 비교) ─────────────────────────────
# 상위 글 4편: 출처를 주어로 한 동사 1000자당 0~0.4 / 「編集部」 0~0.2 / 「たとえば」 0.1~0.6. 우리 초안: 3.3 / 2.2 / 0
ATTRIB_RE = re.compile(r"(によると|によれば|と説明して|と書いて|と紹介して|としています|としていました|"
                       r"(を|と|に)(挙げて|勧めて|呼びかけて|求めて)い(ます|ました))")
ATTRIB_PER_1000 = 1.0      # 출처 이름은 숫자·조사 결과·특정 기관의 권고·인용에만
EDITORIAL_RE, EDITORIAL_MAX = re.compile(r"編集部(では|は|で)"), 2
CAP_PER_1000 = {r"可能(です|になります|となります)": ("〜が可能です", 0.6), r"でしょう[。か]": ("〜でしょう", 1.2)}  # 글 길이에 비례 (상위 글 0~1.0)
EXAMPLE_RE = re.compile(r"たとえば|例えば|具体的には")

# ── 문단 규칙 ─────────────────────────────────────────────────────────────────
# 앞 문장을 받는 말 — 문단의 둘째 문장부터 하나도 없으면 「사실이 따로 놓였을 수 있음」 [§3]
CONNECT_START = re.compile(
    r"^(それ|その|この|こう|こちら|あちら|そこ|ここ|これ|そう|ただ|しかし|でも|ところが|そのため|そこで|つまり|また|さらに|"
    r"一方|なお|まず|次に|最後に|同じ|ほかに|たとえば|例えば|なぜ|だから|では|すると|特に|とくに|逆に|もし|いずれ|どちら|"
    r"どれ|ほか|あと|今回|今では|いまでは|もともと|以前|ふだん|ふつう|こうした|そうした|こんな|そんな)")
CONNECT_IN = re.compile(r"(その|この|こう|こちら|あちら|それ|これ|ので|ため|から、|けれど|けど|なら、|たら、|ば、|ても|ときも|ように|"
                        r"と同じ|と違|とは違|に対し|に加え|だけでなく|ほうが|ぶん)")
FRAME_END = re.compile(r"(分かれています|分けられます|あります|つです|とおりです|通りです)。$")  # 첫 문장이 틀을 말하면 다음 문장들은 그 틀의 항목
SOURCE_OPEN = re.compile(r"によると|によれば|の発表では|では、")
SOURCE_CLOSE = re.compile(r"と[^。、]{0,12}(書いて|説明して|述べて|報じて|伝えて)(い|お)")
VERB_STEMS = {"使": r"使[わいうえおっ]", "入れ": r"入れ", "開": r"開[かきくけこい]", "選": r"選[ばびぶべぼん]",
              "確か": r"確か[めみ]", "許": r"許(可|[さしすせそ])", "出": r"出[しすせそて]"}
LIST_BRIDGE = re.compile(r"(次の|以下の|つです|つあります|とおりです|通りです|順に|順番|手順|ポイント|方法|には|ときは|場合は)[^。]*[。：:]?$|[：:]$")
OK_END = set("すんうたるだかぬねよ")
I_OK = re.compile(r"(な|た|し|さ|く|す|か|ご|る|ら|き|よ|い|ぽ|ど|高|多|早|速|安|低|遅|広|狭|近|遠|強|弱|古|深|浅|重|軽|長|短|若|痛|辛|甘|細|太|丸|黒|白|赤|青|良|悪|怖|鋭|厚|薄|固|硬|暗|明|温|寒|暑|熱|冷|緩|淡|濃|醜|美|偉|幼|賢|鈍)い$")


def is_taigen(s):
    core = re.sub(r"[）」』\)\]]+$", "", s.rstrip("。"))
    if not s.endswith("。") or not core or core in ("はい", "いいえ"):
        return False
    if core[-1] == "い":
        return not I_OK.search(core)
    return core[-1] not in OK_END


def end_key(p):
    s = re.sub(r"[）」』\)\]]+$", "", p.rstrip("。"))
    if re.search(r"(ます|ました|ません)$", s):
        return s[-4:] if s.endswith("ました") else s[-3:]
    return s[-2:]


# ── 프로젝트 설정 ─────────────────────────────────────────────────────────────
def load_local(path):
    """natural-ja.local.md — 「## 허용」 목록의 말은 검사에서 빼고, 「## 바꿀 표기」의 `- A → B` 는 A가 나오면 경고"""
    conf = {"allow": [], "replace": []}
    if not path or not Path(path).is_file():
        return conf
    sec = None
    for ln in Path(path).read_text().splitlines():
        if ln.startswith("## "):
            sec = ln[3:].strip()
            continue
        m = re.match(r"^\s*-\s*(.+)$", ln)
        if not m:
            continue
        item = m.group(1).strip()
        if sec and sec.startswith("허용"):
            conf["allow"].append(item.split("(")[0].split("—")[0].strip())
        elif sec and sec.startswith("바꿀 표기"):
            mm = re.match(r"(.+?)\s*(→|->)\s*([^(—]+)(.*)$", item)
            if mm:
                conf["replace"].append((mm.group(1).strip(), mm.group(3).strip(), mm.group(4).strip(" ()—")))
    return conf


# ── 본문 나누기 ───────────────────────────────────────────────────────────────
STOP_RE = re.compile(r"^#{1,3}\s*(SOURCES|参考(文献|資料|リンク)?|出典|References)\s*$", re.I)


def blocks(text):
    """[(종류, 시작 줄(1부터), [(줄, 문장)…])] — 종류: para / list / break(제목·표·상자 표시 등)"""
    lines = text.splitlines()
    i0 = 0
    m = re.match(r"^---\n.*?\n---\n", text, re.S)
    if m:
        i0 = m.group(0).count("\n")
    out, cur, code = [], None, False

    def close():
        nonlocal cur
        if cur and cur[2]:
            out.append(tuple(cur))
        cur = None
    for i in range(i0, len(lines)):
        st = lines[i].strip()
        if STOP_RE.match(st):   # 출처 목록·참고 문헌부터는 글이 아니다
            break
        if st.startswith("```"):
            code = not code
            close()
            continue
        if code:
            continue
        if not st:
            close()
            continue
        if st.startswith(("#", "|", ">", "<!--", ":::")) or re.fullmatch(r"[-*_ ]{3,}", st):
            close()
            out.append(("break", i + 1, []))
            continue
        is_list = bool(re.match(r"^(-|\*|\d+\.(?!\d))\s", st))
        if is_list:
            close()
            cur = ["list", i + 1, []]
        elif cur is None:
            cur = ["para", i + 1, []]
        for s in sentences(clean(st)):
            if re.search(r"[ぁ-んァ-ヶ一-龯]", s):   # 일본어가 없는 문장(영어 제목·URL)은 보지 않는다
                cur[2].append((i + 1, s))
        if is_list:
            close()
    close()
    return out


def _strip_allowed(s, allow):
    for a in allow:
        if a:
            s = s.replace(a, "「」")
    return s


def check_sentence(s, allow=()):
    """[(수준, 메시지)] — 1문장"""
    uq = _strip_allowed(unquote(s), allow)
    res = []
    for ph, msg, lv in PHRASES:
        if ph in uq:
            res.append((lv, msg))
    for rx, msg, lv in RULES:
        if rx.search(uq):
            res.append((lv, msg))
    return res


def check_paragraph(ss, is_list=False, allow=()):
    """[(줄, 수준, 메시지)] — 한 문단 (ss = [(줄, 문장)…])"""
    res = []
    if not ss:
        return res
    start = ss[0][0]
    txt = unquote("".join(s for _, s in ss))
    kd = txt.count("てください") + txt.count("でください")
    if kd > 2:
        res.append((start, S, f"문단에 「〜てください」 {kd}번 — 문단당 2번까지 [§9]"))
    if txt.count("することで") > 1:
        res.append((start, W, f"문단에 「〜することで」 {txt.count('することで')}번 — 1번까지 [§9]"))
    for nm in set(re.findall(r"[A-Za-z][A-Za-z0-9 .・]{5,}[A-Za-z0-9]|[ァ-ヶー・]{6,}", txt)):
        if nm in allow:
            continue
        if txt.count(nm) >= 3:
            res.append((start, W, f"문단에 「{nm.strip()}」 {txt.count(nm)}번 — 두 번째부터는 줄여 부른다 [§7]"))
    if is_list:
        return res
    # 출처 표시를 머리와 끝에 두 번 [§3]
    if len(SOURCE_OPEN.findall(txt)) + len(SOURCE_CLOSE.findall(txt)) >= 2 and SOURCE_CLOSE.search(txt):
        res.append((start, W, "한 문단에 출처 표시가 두 번(「〜によると」…「〜と書いています」) — 머리에 한 번만 [§3]"))
    # 사실이 따로 놓인 문단 [§3]
    if (len(ss) >= 3 and not FRAME_END.search(ss[0][1])
            and not any(CONNECT_START.match(s) or CONNECT_IN.search(unquote(s)) for _, s in ss[1:])):
        res.append((start, W, f"문단의 {len(ss)}문장이 앞 문장을 받지 않고 따로 놓임 — 「왜 → 그래서」·「その」「ただ」로 잇는다 [§3]"))
    # 같은 동사가 한 문장에 3번, 두 문장 안에 4번 [§9]
    for k in range(len(ss)):
        one = unquote(ss[k][1])
        two = one + unquote(ss[k + 1][1] if k + 1 < len(ss) else "")
        hit = [n for n, p in VERB_STEMS.items() if len(re.findall(p, one)) >= 3 or len(re.findall(p, two)) >= 4]
        if hit:
            res.append((ss[k][0], W, f"「{hit[0]}」가 한두 문장 안에 몰림 — 하나를 다른 말로·문장을 합친다 [§9]"))
            break
    ends = [end_key(s) for _, s in ss if s.endswith("。")]
    for j in range(len(ends) - 2):
        if ends[j] == ends[j + 1] == ends[j + 2]:
            res.append((ss[j][0], S, f"같은 어미 「〜{ends[j]}。」 3연속 [§9]"))
            break
    if len(ss) >= 3 and not any(jlen(s) <= 40 for _, s in ss):
        res.append((start, W, "문단의 문장이 모두 40자를 넘음 — 하나를 나눈다(채우기 문장은 더하지 않는다) [§9]"))
    for i, s in ss:
        if is_taigen(s):
            res.append((i, W, f"体言止め 후보 「…{s[-12:]}」 — 글당 1~2번까지 [§9]"))
    return res


def check_text(text, local=None):
    """[(줄, 수준, 메시지)] — 글 전체"""
    conf = local if isinstance(local, dict) else load_local(local)
    allow = conf["allow"]
    res = []
    bs = blocks(text)
    all_s = []
    for k, (kind, start, ss) in enumerate(bs):
        for i, s in ss:
            all_s.append((i, s))
            for lv, msg in check_sentence(s, allow):
                res.append((i, lv, f"{msg}: 「{s[:30]}…」"))
            for a, b, why in conf["replace"]:
                if a in unquote(s):
                    res.append((i, W, f"「{a}」 → 「{b}」 (이 프로젝트 표기{': ' + why if why else ''}): 「{s[:30]}…」"))
        if kind in ("para", "list"):
            res.extend(check_paragraph(ss, kind == "list", allow))
        # 목록 앞 다리 문장 [§3]
        if kind == "list" and k > 0 and bs[k - 1][0] == "para" and (k + 1 < len(bs) and bs[k + 1][0] == "list"):
            prev = bs[k - 1][2][-1][1] if bs[k - 1][2] else ""
            if prev and not LIST_BRIDGE.search(prev):
                res.append((start, W, f"목록 앞에 다리 문장이 없음(「手順は次の4つです」 등) — 앞 문장: 「{prev[:25]}…」 [§3]"))
    joined = unquote("".join(s for _, s in all_s))
    for w, (mx, how) in REPEAT_MAX.items():
        c = joined.count(w)
        if c > mx:
            res.append((0, W, f"「{w}」 {c}번 — 같은 말이 몰림(글당 {mx}번까지). {how} [§9]"))
    for p, (name, mx, how) in REPEAT_RE.items():
        c = len(re.findall(p, joined))
        if c > mx:
            res.append((0, W, f"「{name}」 {c}번 — 글당 {mx}번까지. {how}"))
    for w in VAGUE_WORDS:
        c = joined.count(w)
        if c > VAGUE_MAX:
            res.append((0, W, f"흐린 말 「{w}」 {c}번 — 글당 {VAGUE_MAX}번까지. 숫자·대상·이유를 구체적으로 [§8]"))
    n = len(re.findall(r"結論から(言うと|言えば|いうと|いえば)", joined))
    if n > 1:
        res.append((0, S, f"「結論から言うと」 {n}번 — 되풀이하지 않는다 [§8]"))
    if joined.count("ぜひ") > 1:
        res.append((0, S, f"「ぜひ」 {joined.count('ぜひ')}번 — 글당 1번까지 [§8]"))
    res.extend(voice_checks(text, joined))
    return res


def voice_checks(text, joined):
    """§11 해설 글의 목소리 — 글 전체 비율 (D114)"""
    out = []
    n_chars = max(1, jlen(re.sub(r"[「」]", "", joined)))
    a = len(ATTRIB_RE.findall(joined))
    if a / n_chars * 1000 > ATTRIB_PER_1000:
        out.append((0, W, f"출처를 주어로 한 문장 {a}번(1000자당 {a / n_chars * 1000:.1f}) — 조사 보고서 말투. 일반 설명은 글이 자기 말로 하고, "
                          f"출처 이름은 숫자·조사 결과·특정 기관의 권고·인용에만(1000자당 {ATTRIB_PER_1000:g}까지) [§11]"))
    e = len(EDITORIAL_RE.findall(joined))
    if e > EDITORIAL_MAX:
        out.append((0, W, f"「編集部では」 {e}번 — 글당 {EDITORIAL_MAX}번까지. 권하는 말은 「〜がおすすめです」로, 「編集部」는 의견이 갈리는 판단에만 [§11]"))
    for p, (name, per) in CAP_PER_1000.items():
        c = len(re.findall(p, joined))
        mx = max(2, int(per * n_chars / 1000))
        if c > mx:
            out.append((0, W, f"「{name}」 {c}번 — 이 길이면 {mx}번까지(1000자당 {per:g}) [§11]"))
    secs = [h for h in re.findall(r"^## (.+)$", text, re.M)
            if not re.search(r"SOURCES|よくある質問|FAQ|まとめ|[가-힣]", h)]
    ex = len(EXAMPLE_RE.findall(joined))
    if len(secs) >= 3 and ex < (len(secs) + 1) // 2:
        out.append((0, W, f"「たとえば」 예 {ex}번(본문 섹션 {len(secs)}개) — 추상적인 설명 뒤에는 독자 업무에 가까운 예를 하나씩 [§11]"))
    return out


def width(s):
    import unicodedata
    return sum(1 if unicodedata.east_asian_width(c) in "WFA" else 0.5 for c in s.strip())


def meta_shape(text, sentence_rules=True):
    """메타 설명·요약 같은 짧은 소개문의 모양 [§10] — [메시지]"""
    t = TAG_RE.sub("", text or "").strip()
    if not t:
        return []
    ss = sentences(t)
    out = []
    if len(ss) == 1 and width(t) > 90:
        out.append("한 문장에 다 넣음 — 두 문장으로: 핵심 하나 + 덧붙이는 것(「〜も」) [§10]")
    for s in ss:
        if width(s) > 80:
            out.append(f"문장이 전각 {width(s):g}자 — 80자까지: 「{s[:20]}…」 [§10]")
        if s.count("、") >= 4:
            out.append(f"읽점 {s.count('、')}개 — 늘어놓기가 길다(3개까지): 「{s[:20]}…」 [§10]")
        if sentence_rules:
            out.extend(msg for _, msg in check_sentence(s))
    ends = [re.sub(r"[。.]$", "", s)[-4:] for s in ss]
    if len(ends) >= 2 and len(set(ends)) < len(ends):
        out.append("같은 끝맺음(동사)을 두 번 — 「説明します」「まとめました」처럼 바꾼다 [§10]")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--local", help="natural-ja.local.md (없으면 현재 폴더에서 찾는다)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    local = a.local or ("natural-ja.local.md" if Path("natural-ja.local.md").is_file() else None)
    res = check_text(Path(a.file).read_text(), local)
    if a.json:
        print(json.dumps([{"line": l, "level": lv, "message": m} for l, lv, m in res], ensure_ascii=False, indent=1))
        return 0
    for l, lv, m in sorted(res, key=lambda x: (x[0], x[1] != S)):
        print(f"{'❗' if lv == S else '⚠'} {str(l) + '행 ' if l else ''}{m}")
    print(f"\n{len(res)}건 (❗ 거의 늘 고침 {sum(lv == S for _, lv, _ in res)} / ⚠ 다시 봄) — 자연스러우면 그대로 둔다 (guide.md 0장)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
