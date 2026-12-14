"""바이블물음표 인스타 카드뉴스 렌더러.

ig_cards.py와 같은 인터페이스: validate(item), render(item, out_dir, chrome=None) -> [경로...]
item["kind"] == "bible" 인 글에만 쓴다. HTML을 만들어 Playwright(Chrome)로 1080x1350 JPEG를 찍는다.

카드 종류: cover · point · views · flow · link · end  (cover로 시작, end로 끝, 3~10장)
양식(theme) 4종: paper(크림·네이비 세리프) · night(남색·금) · sage(세이지·올리브) · ink(흰·검정 고딕)
theme를 적지 않으면 posted-ig/ 최근 바이블물음표 글과 겹치지 않게 자동으로 고른다.
상단 띠: 왼쪽 ref(예: "창세기 15장"), 오른쪽 topic(예: "당시 풍습"). 회차 정보는 카드에 찍지 않는다.
"""
import glob
import html
import json
import os
import random
import re

W, H = 1080, 1350
BRAND = "바이블물음표"
HANDLE = "@bible.mulumpyo"
THEMES = ["paper", "night", "sage", "ink"]
TYPES = {"cover", "point", "views", "flow", "link", "end"}

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@400;600;800'
         '&family=Noto+Sans+KR:wght@400;500;700;900&display=block" rel="stylesheet">')

PALETTE = {
    "paper": dict(bg="#F4EFE4", ink="#1F2A44", accent="#B5452E", muted="#7B7569", box="#FFFDF8",
                  line="#C9BFAA", serif=True),
    "night": dict(bg="#121A2B", ink="#F3ECDC", accent="#D7B46A", muted="#9AA3B8", box="#1C2740",
                  line="#33405E", serif=True),
    "sage":  dict(bg="#E4EADC", ink="#22301F", accent="#5E7A3F", muted="#6E7A66", box="#F7F8F2",
                  line="#B9C5AB", serif=True),
    "ink":   dict(bg="#FFFFFF", ink="#121212", accent="#C8102E", muted="#777777", box="#F4F4F4",
                  line="#DDDDDD", serif=False),
}

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1350px;overflow:hidden}
body{font-family:'Noto Sans KR','Noto Sans CJK KR',sans-serif;color:var(--ink);background:var(--bg);
  -webkit-font-smoothing:antialiased;word-break:keep-all;line-height:1.35}
.serif{font-family:'Noto Serif KR','Noto Serif CJK KR',serif}
.page{position:relative;width:1080px;height:1350px;padding:88px 84px 200px;background:var(--bg);
  display:flex;flex-direction:column}
.page.ink{padding:96px 84px 200px}
em{font-style:normal;color:var(--accent)}
.top{display:flex;justify-content:space-between;align-items:center;font-size:26px;color:var(--muted);
  font-weight:500;letter-spacing:.02em}
.top .chip{border:2px solid var(--line);border-radius:999px;padding:6px 18px;color:var(--ink)}
.foot{position:absolute;left:84px;right:84px;bottom:64px;display:flex;justify-content:space-between;
  align-items:flex-end;font-size:24px;color:var(--muted)}
.foot b{font-weight:700;color:var(--ink);letter-spacing:.04em}
.foot .num{font-variant-numeric:tabular-nums}
.body{flex:1;display:flex;flex-direction:column;min-height:0}
.fit{min-height:0;overflow:hidden}
.kicker{display:inline-block;font-size:28px;font-weight:700;color:var(--accent);letter-spacing:.06em;
  margin-bottom:22px}
.ref{font-size:30px;color:var(--muted);font-weight:500;margin-bottom:12px}
.ref b{color:var(--ink);font-weight:700}
h1{font-size:1em;font-weight:800;line-height:1.3}
h2{font-size:66px;font-weight:800;line-height:1.28;margin-bottom:38px}
.serifT h2,.serifT h1{font-family:'Noto Serif KR','Noto Serif CJK KR',serif}
p.text{font-size:44px;line-height:1.6;font-weight:400}
p.text+p.text{margin-top:26px}
.note{margin-top:auto;padding-top:26px;padding-right:210px;font-size:26px;color:var(--muted);line-height:1.5}
.wm{position:absolute;right:70px;bottom:120px;font-size:150px;font-weight:900;line-height:1;color:var(--line);opacity:.45;z-index:0;letter-spacing:-.03em;font-family:'Noto Sans KR','Noto Sans CJK KR',sans-serif}
.rule{height:2px;background:var(--line);margin:30px 0}
.box{background:var(--box);border-radius:22px;padding:34px 38px}
.views{display:flex;flex-direction:column;gap:22px;flex:1;min-height:0}
.view{background:var(--box);border-left:10px solid var(--accent);border-radius:16px;padding:28px 34px}
.view .lab{font-size:27px;font-weight:700;color:var(--accent);margin-bottom:10px;letter-spacing:.03em}
.view .txt{font-size:38px;line-height:1.55}
.steps{display:flex;flex-direction:column;flex:1;min-height:0;position:relative;padding-left:66px}
.steps:before{content:'';position:absolute;left:21px;top:16px;bottom:16px;width:4px;background:var(--line)}
.step{position:relative;padding:14px 0 26px}
.step:before{content:'';position:absolute;left:-58px;top:26px;width:28px;height:28px;border-radius:50%;
  background:var(--accent);border:6px solid var(--bg)}
.step .lab{font-size:27px;font-weight:700;color:var(--accent);margin-bottom:6px}
.step .txt{font-size:40px;line-height:1.5}
.cover .q{flex:1;display:flex;flex-direction:column;justify-content:center;min-height:0}
.cover h1{font-size:1em}
.cover .sub{font-size:32px;color:var(--muted);margin-top:34px;font-weight:500}
.cover .tag{font-size:28px;color:var(--accent);font-weight:700;margin-top:18px}
.badge{display:inline-block;font-size:27px;font-weight:700;padding:10px 22px;border-radius:12px;
  background:var(--accent);color:var(--bg);letter-spacing:.03em}
.end .take{font-size:50px;line-height:1.5;font-weight:600;margin:38px 0}
.end .cta{font-size:34px;color:var(--muted);line-height:1.5}
.end .next{margin-top:auto;font-size:28px;color:var(--muted);border-top:2px solid var(--line);padding-top:24px}
.bignum{position:absolute;right:70px;top:120px;font-size:300px;font-weight:900;line-height:1;color:var(--box);
  z-index:0;letter-spacing:-.04em}
.top,.body{position:relative;z-index:1}
.quote{font-family:'Noto Serif KR','Noto Serif CJK KR',serif;font-size:220px;line-height:.6;color:var(--accent);
  font-weight:800;margin-bottom:10px;opacity:.9}
.frame{position:absolute;inset:34px;border:3px solid var(--line);border-radius:6px;pointer-events:none}
.frame:after{content:'';position:absolute;inset:8px;border:1px solid var(--line);border-radius:3px}
"""

FIT_JS = """
() => {
  for (const el of document.querySelectorAll('.fit')) {
    let size = parseFloat(getComputedStyle(el).fontSize);
    const min = 18;
    let guard = 0;
    while (el.scrollHeight > el.clientHeight + 1 && size > min && guard++ < 80) {
      size -= 1; el.style.fontSize = size + 'px';
    }
  }
}
"""


def esc(s):
    return html.escape(str(s))


def rich(s):
    """*별표*로 감싼 부분을 강조색으로."""
    s = esc(s)
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)


def lines(ls, sep="<br>"):
    if isinstance(ls, str):
        ls = [ls]
    return sep.join(rich(x) for x in ls)


def _recent_themes(n=2):
    recs = []
    for path in glob.glob("posted-ig/*.json"):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        if d.get("kind") != "bible":
            continue
        recs.append((d.get("posted_at", ""), d.get("theme", "paper")))
    recs.sort()
    return [t for _, t in recs[-n:]]


def choose_theme(item, avoid=()):
    t = item.get("theme")
    if t in THEMES:
        return t
    used = set(_recent_themes(2)) | set(avoid)
    pool = [x for x in THEMES if x not in used] or THEMES
    t = random.choice(pool)
    item["theme"] = t
    return t


def validate(item):
    if item.get("kind") != "bible":
        raise ValueError("kind는 'bible'이어야 합니다")
    for k in ("slug", "ref", "caption", "cards"):
        if k not in item:
            raise ValueError(f"{k} 항목이 없습니다")
    cards = item["cards"]
    if not 3 <= len(cards) <= 10:
        raise ValueError("cards는 3~10장")
    if cards[0].get("type") != "cover":
        raise ValueError("첫 장은 cover")
    if cards[-1].get("type") != "end":
        raise ValueError("마지막 장은 end")
    for i, c in enumerate(cards):
        t = c.get("type")
        if t not in TYPES:
            raise ValueError(f"{i+1}번째 카드 type이 잘못됨: {t}")
        if t == "cover":
            q = c.get("question")
            if not q or not 1 <= len(q if isinstance(q, list) else [q]) <= 4:
                raise ValueError("cover.question은 1~4줄")
        if t in ("point", "link") and not c.get("body"):
            raise ValueError(f"{i+1}번째 {t} 카드에 body가 없습니다")
        if t == "views" and not 2 <= len(c.get("views", [])) <= 3:
            raise ValueError("views는 2~3개")
        if t == "flow" and not 3 <= len(c.get("steps", [])) <= 5:
            raise ValueError("steps는 3~5개")
        if t == "end" and not c.get("takeaway"):
            raise ValueError("end 카드에 takeaway가 없습니다")
    if "theme" in item and item["theme"] not in THEMES:
        raise ValueError(f"theme는 {THEMES} 중 하나")
    if len(item["caption"]) > 2200:
        raise ValueError("caption은 2,200자 이하")


# ---------- 조각 ----------

def top(item, theme, label=None):
    ref = esc(item["ref"])
    topic = esc(label or item.get("topic", "성경 속 궁금증"))
    if theme == "ink":
        return f'<div class="top"><span class="chip">{topic}</span><span>{ref}</span></div>'
    return f'<div class="top"><span>{ref}</span><span>{topic}</span></div>'


def foot(i, n, handle):
    return (f'<div class="foot"><span><b>{BRAND}</b> &nbsp;{esc(handle)}</span>'
            f'<span class="num">{i}/{n}</span></div>')


def page(theme, inner, cls=""):
    pal = PALETTE[theme]
    serif = " serifT" if pal["serif"] else ""
    frame = '<div class="frame"></div>' if theme == "paper" else ""
    return f'<div class="page {theme}{serif} {cls}">{frame}{inner}</div>'


def cover_html(item, c, theme, i, n, handle):
    q = c["question"]
    qs = q if isinstance(q, list) else [q]
    size = {1: 104, 2: 96, 3: 84, 4: 74}[len(qs)]
    sub = f'<div class="sub">{rich(c["sub"])}</div>' if c.get("sub") else ""
    tag = f'<div class="tag">{esc(c["tag"])}</div>' if c.get("tag") else ""
    kicker = c.get("kicker") or "성경 속 궁금증"
    if theme == "night":
        body = (f'<div class="q fit" style="font-size:{size}px"><div class="quote">“</div>'
                f'<h1>{lines(qs)}</h1>{sub}{tag}</div>')
    elif theme == "sage":
        body = (f'<div class="q fit" style="font-size:{size}px;justify-content:flex-end">'
                f'<span class="badge" style="align-self:flex-start;margin-bottom:40px">{esc(kicker)}</span>'
                f'<h1>{lines(qs)}</h1>{sub}{tag}</div>')
    elif theme == "ink":
        m = re.search(r"(\d+)\s*장", item["ref"])
        num = m.group(1).zfill(2) if m else "Q"
        body = (f'<div class="bignum">{num}</div>'
                f'<div class="q fit" style="font-size:{size}px"><div class="kicker">{esc(kicker)}</div>'
                f'<h1>{lines(qs)}</h1>{sub}{tag}</div>')
    else:  # paper
        body = (f'<div class="q fit" style="font-size:{size}px;text-align:center;align-items:center">'
                f'<div class="kicker">{esc(kicker)}</div><h1>{lines(qs)}</h1>{sub}{tag}</div>')
    return page(theme, top(item, theme) + body + foot(i, n, handle), "cover")


def point_html(item, c, theme, i, n, handle, link=False):
    ref = f'<div class="ref"><b>{esc(c["ref"])}</b></div>' if c.get("ref") else ""
    kicker = c.get("kicker") or ("신약에서 다시" if link else "막히는 곳")
    arrow = " →" if link else ""
    title = f'<h2>{lines(c["title"])}</h2>' if c.get("title") else ""
    body = c["body"]
    paras = body if isinstance(body, list) else [body]
    ptxt = "".join(f'<p class="text">{rich(p)}</p>' for p in paras)
    note = f'<div class="note">{rich(c["note"])}</div>' if c.get("note") else ""
    wm = ""
    m = re.search(r"(\d+)[:：]", c.get("ref", ""))
    if m:
        wm = f'<div class="wm">{m.group(1)}</div>'
    inner = (f'<div class="body"><div class="kicker">{esc(kicker)}{arrow}</div>{ref}'
             f'<div class="fit" style="flex:1;font-size:44px">{title}{ptxt}</div>{note}</div>')
    return page(theme, top(item, theme) + inner + foot(i, n, handle) + wm)


def views_html(item, c, theme, i, n, handle):
    kicker = c.get("kicker") or "해석이 갈리는 대목"
    ref = f'<div class="ref"><b>{esc(c["ref"])}</b></div>' if c.get("ref") else ""
    title = f'<h2>{lines(c["title"])}</h2>' if c.get("title") else ""
    vs = "".join(f'<div class="view"><div class="lab">{rich(l)}</div><div class="txt">{rich(t)}</div></div>'
                 for l, t in c["views"])
    note = f'<div class="note">{rich(c["note"])}</div>' if c.get("note") else ""
    inner = (f'<div class="body"><div class="kicker">{esc(kicker)}</div>{ref}'
             f'<div class="fit" style="flex:1;font-size:34px;display:flex;flex-direction:column">{title}'
             f'<div class="views">{vs}</div></div>{note}</div>')
    return page(theme, top(item, theme) + inner + foot(i, n, handle))


def flow_html(item, c, theme, i, n, handle):
    kicker = c.get("kicker") or "흐름 한눈에"
    title = f'<h2>{lines(c["title"])}</h2>' if c.get("title") else ""
    st = "".join(f'<div class="step"><div class="lab">{rich(l)}</div><div class="txt">{rich(t)}</div></div>'
                 for l, t in c["steps"])
    note = f'<div class="note">{rich(c["note"])}</div>' if c.get("note") else ""
    inner = (f'<div class="body"><div class="kicker">{esc(kicker)}</div>'
             f'<div class="fit" style="flex:1;font-size:36px;display:flex;flex-direction:column">{title}'
             f'<div class="steps">{st}</div></div>{note}</div>')
    return page(theme, top(item, theme) + inner + foot(i, n, handle))


def end_html(item, c, theme, i, n, handle):
    title = c.get("title") or ["오늘의", "한 줄 정리"]
    cta = c.get("cta") or "저장해 두고 이 대목을 읽을 때 다시 꺼내 보세요."
    nxt = f'<div class="next">{rich(c["next"])}</div>' if c.get("next") else ""
    inner = (f'<div class="body end"><div class="kicker">정리</div>'
             f'<div class="fit" style="flex:1;font-size:72px;display:flex;flex-direction:column">'
             f'<h1 style="font-size:1em">{lines(title)}</h1>'
             f'<div class="take">{rich(c["takeaway"])}</div><div class="cta">{rich(cta)}</div></div>{nxt}</div>')
    return page(theme, top(item, theme) + inner + foot(i, n, handle))


def deck_html(item):
    theme = choose_theme(item)
    pal = PALETTE[theme]
    handle = item.get("handle") or HANDLE
    cards = item["cards"]
    n = len(cards)
    pages = []
    for i, c in enumerate(cards, 1):
        t = c["type"]
        if t == "cover":
            pages.append(cover_html(item, c, theme, i, n, handle))
        elif t == "point":
            pages.append(point_html(item, c, theme, i, n, handle))
        elif t == "link":
            pages.append(point_html(item, c, theme, i, n, handle, link=True))
        elif t == "views":
            pages.append(views_html(item, c, theme, i, n, handle))
        elif t == "flow":
            pages.append(flow_html(item, c, theme, i, n, handle))
        else:
            pages.append(end_html(item, c, theme, i, n, handle))
    vars_ = ";".join(f"--{k}:{v}" for k, v in pal.items() if k != "serif")
    return (f'<!doctype html><html><head><meta charset="utf-8">{FONTS}<style>{CSS}'
            f':root{{{vars_}}}</style></head><body>' + "".join(pages) + "</body></html>")


def render(item, out_dir, chrome=None):
    from playwright.sync_api import sync_playwright
    validate(item)
    os.makedirs(out_dir, exist_ok=True)
    for old in glob.glob(os.path.join(out_dir, "*.jpg")):
        os.remove(old)
    doc = deck_html(item)
    chrome = chrome or os.environ.get("CHROME_PATH") or "/usr/bin/google-chrome"
    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        pg = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        try:
            pg.set_content(doc, wait_until="networkidle", timeout=60000)
        except Exception:
            pg.set_content(doc, wait_until="load", timeout=30000)
        pg.wait_for_timeout(300)
        pg.evaluate(FIT_JS)
        pages = pg.query_selector_all(".page")
        for i, el in enumerate(pages, 1):
            path = os.path.join(out_dir, f"{i}.jpg")
            el.screenshot(path=path, type="jpeg", quality=92)
            paths.append(path)
        browser.close()
    return paths


if __name__ == "__main__":
    import sys
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    with open(src, encoding="utf-8") as f:
        item = json.load(f)
    out = out or os.path.join("cards", item["slug"])
    for pth in render(item, out):
        print(pth)
