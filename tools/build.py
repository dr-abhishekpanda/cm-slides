"""Compile deck sources into single-file HTML decks.

src/<file>.html  ->  decks/<file>.html   (complete page, images embedded, works offline apart from web fonts)
                 ->  build/artifact/<file>.html (same deck without the outer document tags, for claude.ai previews)

A source file starts with a <!--meta {json} --> block, followed by <section> slides and an optional <script>.
The build adds the title sheet, running heads, page numbers, footers (source + image credit) and the reference sheet.

Usage: python3 tools/build.py [file-stem ...]   (no argument = build all)
"""
import base64, html, json, mimetypes, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT, ART, IMG = ROOT / "src", ROOT / "decks", ROOT / "build/artifact", ROOT / "img"
CSS = (ROOT / "engine/deck.css").read_text()
JS = (ROOT / "engine/deck.js").read_text()
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,300..700;1,9..144,300..600'
         '&family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;0,700;1,400&display=swap" rel="stylesheet">')
AUTHOR = ('<b>Prepared by:</b> Dr. Abhishek Panda, MD Community Medicine<br>'
          '<b>Email:</b> support@dr-abhishekpanda-cm.app')
CHROME = '''<div id="notes" hidden></div>
<div id="toc" hidden><ol id="tocList"></ol></div>
<nav id="bar" aria-label="Slide controls">
  <button id="bPrev" aria-label="Previous">&larr;</button><button id="bNext" aria-label="Next">&rarr;</button>
  <span id="count"></span><div class="grow"><div id="prog"></div></div>
  <span id="clock" title="Start or pause the 60-minute timer">00:00 / 60</span>
  <button id="bToc" class="hide-sm" title="Contents (O)">Contents</button>
  <button id="bNotes" class="hide-sm" title="Speaker notes (N)">Notes</button>
  <button id="bFs" title="Full screen (F)">&#x26F6;</button>
</nav>'''


def credit(name):
    j = IMG / (Path(name).stem + ".json")
    if j.exists():
        c = json.loads(j.read_text())
        return f'{c["artist"]}, {c["license"]}, via {c["via"]}'
    return None


def embed(m):
    p = IMG / m.group(1)
    if not p.exists():
        print(f"  ! missing image img/{m.group(1)}: placeholder used")
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><rect width="400" height="300" fill="#ECEEE7"/>'
               '<text x="200" y="155" text-anchor="middle" font-family="monospace" font-size="16" fill="#7B877E">IMAGE: ' + m.group(1) + '</text></svg>')
        return f'src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}"'
    mime = mimetypes.guess_type(p.name)[0] or "image/jpeg"
    return f'src="data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"'


PRESENTER = ('<div class="presenter" contenteditable="true" spellcheck="false" role="textbox" aria-multiline="true" '
             'aria-label="Presenter\'s name, designation and affiliation" '
             'data-ph="[Presenter\'s Name, Designation &amp; Affiliation]" '
             'title="Click to type the presenter\'s name, designation and affiliation"></div>')


def run_head(first, second=None):
    """Running head: first part teal, second part amber (styled in deck.css)."""
    s = f"<b>{first}</b>" + (f'<span class="dot"> · </span><span class="r2">{second}</span>' if second else "")
    return f'<div class="run"><span>{s}</span><span class="pn"></span></div>'


def slide(attrs, body, short):
    a = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
    title = a.get("data-title", "")
    run = a.get("data-run", title)
    cls = a.get("class", "")
    head = run_head(short, run)
    if "section" in cls.split():
        head = run_head(short)
    foot = ""
    srcs = [f'<span class="src">{a["data-src"]}</span>'] if a.get("data-src") else []
    imgs = []
    for n in dict.fromkeys(re.findall(r'src="img/([^"]+)"', body)):
        c = credit(n)
        if c and c not in imgs:
            imgs.append(c)
    if imgs:
        srcs.append(f'<span class="img">{"; ".join(imgs)}</span>')
    if srcs:
        foot = '<div class="foot">' + "".join(srcs) + "</div>"
    tab = f'<div class="tab">{a["data-tab"]}</div>' if a.get("data-tab") else ""
    if tab:
        cls += " has-tab"
    keep = " ".join(f'{k}="{v}"' for k, v in a.items() if k not in ("class", "data-src", "data-tab", "data-run"))
    return f'<section class="slide {cls.strip()}" {keep}>{head}{body}{foot}{tab}</section>'


def build(path):
    raw = path.read_text()
    m = re.match(r"\s*<!--meta(.*?)-->", raw, re.S)
    meta = json.loads(m.group(1))
    rest = raw[m.end():]
    style = ""
    st = re.search(r"\s*<style>(.*?)</style>", rest, re.S)
    if st:
        style, rest = st.group(1), rest[:st.start()] + rest[st.end():]
    script = ""
    sm = re.search(r"<script>(.*?)</script>\s*$", rest, re.S)
    if sm:
        script, rest = sm.group(1), rest[:sm.start()]
    short = meta["short"]
    found = re.findall(r"<section([^>]*)>(.*?)</section>", rest, re.S)
    slides = [slide(a, b, short) for a, b in found]
    codes = "".join(f'<span class="chip">{c}</span>' for c in meta.get("codes", []))
    # Contents page (page 2): the topic list from meta "sub", each item linked to its page
    items = [x.strip() for x in meta.get("sub", "").split(";") if x.strip()]
    contents = ""
    if len(items) >= 3:
        norm = lambda s: re.sub(r"[^a-z0-9]+", " ", html.unescape(re.sub(r"<[^>]+>", "", s)).lower()).strip()
        where = {}
        for j, (a, _) in enumerate(found):
            where.setdefault(norm(dict(re.findall(r'([\w-]+)="([^"]*)"', a)).get("data-title", "")), j + 3)
        lis = "".join(f'<li><a class="ti" href="#s{where[norm(it)]}"><span class="pg">{where[norm(it)]:02d}</span><span>{it}</span></a></li>'
                      if norm(it) in where else f'<li><span class="ti"><span class="pg"></span><span>{it}</span></span></li>' for it in items)
        contents = (f'<section class="slide contents" data-title="Contents">{run_head(short, "Contents")}'
                    f'<h2>Contents</h2><ol class="toc-list{" many" if len(items) > 14 else ""}">{lis}</ol>'
                    '<aside class="notes"><p>The topics for this hour. Each one links to its page; O opens the full page list.</p></aside></section>')
    sub = "" if contents or not meta.get("sub") else f'<p class="sub">{meta["sub"]}</p>'
    title = (f'<section class="slide title" data-title="Title">{run_head("Community Medicine", meta.get("part", ""))}'
             f'{meta.get("art","")}<h1{' class="long"' if len(re.sub(r"<[^>]+>", "", meta["title"])) > 26 else ""}>{meta["title"]}</h1>{sub}'
             f'<div class="codes">{codes}</div>{PRESENTER}<div class="tag">#CM-APP</div>'
             f'<aside class="notes"><p>{meta.get("notes","")}</p><p>Before you start, click the line at the bottom left and type your name, designation and affiliation; this browser remembers it for every deck.</p>'
             '<p>Keys: &rarr; / Space next, &larr; back, N notes, O contents, F full screen, B blank screen. Click the clock to start the 60-minute timer.</p></aside></section>')
    rl = meta.get("refs", [])
    refs = "".join(f"<li>{r}</li>" for r in rl)
    # longer lists get smaller type so they clear the byline at the foot of the page
    fs, lh, gap = (22, 1.42, 9) if len(rl) <= 8 else (19, 1.38, 7) if len(rl) <= 11 else (17, 1.34, 5)
    ref = (f'<section class="slide" data-title="References">{run_head(short, "References")}'
           f'<h2 class="xs">References</h2><ol style="font-size:{fs}px;line-height:{lh};padding-left:30px;max-width:1300px;display:grid;gap:{gap}px">{refs}</ol>'
           f'<div class="by" style="position:absolute;left:168px;bottom:40px;font-family:var(--font-mono);font-size:17px;color:var(--ink-soft);line-height:1.6">{AUTHOR}</div>'
           f'<div style="position:absolute;right:120px;bottom:40px;font-family:var(--font-mono);font-size:20px;letter-spacing:.14em;color:var(--amber)">#CM-APP</div></section>')
    body = "\n".join([title] + ([contents] if contents else []) + slides + [ref])
    body = re.sub(r'src="img/([^"]+)"', embed, body)
    page_title = html.unescape(re.sub(r"<[^>]+>", "", meta["title"])).strip()
    inner = (f'<title>{page_title}</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n'
             f'<meta name="description" content="{html.escape(meta.get("desc",""))}">\n{FONTS}\n<style>{CSS}{style}</style>\n'
             f'<div id="viewport"><div id="stage">\n{body}\n</div></div>\n{CHROME}\n'
             f'<script>window.POLL_URL="";</script>\n<script>{JS}</script>\n'
             + (f"<script>(function(){{{script}}})();</script>\n" if script else ""))
    full = ('<!doctype html>\n<html lang="en-IN">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
            + inner.replace("<div id=\"viewport\">", "</head>\n<body>\n<div id=\"viewport\">", 1) + "</body>\n</html>\n")
    OUT.mkdir(exist_ok=True); ART.mkdir(parents=True, exist_ok=True)
    (OUT / path.name).write_text(full)
    (ART / path.name).write_text(inner)
    print(f"built {path.stem}: {len(slides) + 2 + bool(contents)} slides, {len(full)//1024} KB")


if __name__ == "__main__":
    stems = sys.argv[1:]
    for p in sorted(SRC.glob("*.html")):
        if not stems or p.stem in stems or any(p.stem.startswith(s) for s in stems):
            build(p)
