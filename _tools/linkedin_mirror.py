#!/usr/bin/env python3
"""Mirror LinkedIn posts into the blog.

Each mirrored post becomes one file in _posts/, with the text as it was written
on LinkedIn, the original date and a link back to the post. A ledger in
_data/linkedin_mirror.json records every post that was mirrored or deliberately
left out, so nothing is mirrored twice.

Usage (python3, standard library only):

  linkedin_mirror.py add  --url <post url> [--text-file F] [--date ISO] [--title T]
                          [--lang en|pt] [--image FILE ...] [--images all|none]
                          [--image-alt TEXT] [--no-commit] [--no-push]
  linkedin_mirror.py skip --url <post url> --reason "<why it is not mirrored>"
  linkedin_mirror.py check --url <post url> [--url ...]     which of these are new
  linkedin_mirror.py list
  linkedin_mirror.py push                                   commit and push what is pending

`add` reads the post's public page (text, date, author, images). When the page
is not public, give --text-file and --date. It refuses a post whose public page
names another author. Run from anywhere; under WSL it uses the Windows git.
"""
import argparse
import datetime
import html
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.request
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Sao_Paulo")
except Exception:  # pragma: no cover
    TZ = datetime.timezone(datetime.timedelta(hours=-3))

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "_data" / "linkedin_mirror.json"
POSTS = ROOT / "_posts"
IMG_DIR = ROOT / "images" / "blog"
AUTHOR = "Ruan Chaves Rodrigues"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
TITLE_MAX = 140
EXCERPT_MAX = 200
URN_RE = re.compile(r"urn:li:(activity|ugcPost|share):(\d+)")
URL_RE = re.compile(r"https?://[^\s<>\"]+")
HASHTAG_TAIL_RE = re.compile(r"(?:[ \t\r\n]*#[^\s#]+)+[ \t\r\n]*$")


# ---------------------------------------------------------------- ledger

def load_ledger():
    if LEDGER.exists():
        return json.loads(LEDGER.read_text(encoding="utf-8"))
    return {"version": 1, "posts": {}, "links": {}}


def save_ledger(led):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(led, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    LEDGER.write_text(text, encoding="utf-8", newline="\n")


def ids_from(url):
    """Every LinkedIn id found in a post URL or URN, as strings."""
    ids = [m.group(2) for m in URN_RE.finditer(url.replace("%3A", ":"))]
    ids += re.findall(r"(?:activity|ugcPost|share)[-:](\d{15,})", url)
    seen, out = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def find_entry(led, ids):
    for key, entry in led["posts"].items():
        known = {key, *entry.get("aliases", [])}
        if known & set(ids):
            return key, entry
    return None, None


def normalise_url(url):
    m = URN_RE.search(url.replace("%3A", ":"))
    if m:
        return "https://www.linkedin.com/feed/update/urn:li:%s:%s/" % (m.group(1), m.group(2))
    return url.split("?")[0]


# ---------------------------------------------------------------- fetching

def http_get(url, binary=False, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "replace")


def public_post(url):
    """The post as LinkedIn's public page states it, or None when it is not public."""
    try:
        page = http_get(url)
    except Exception as e:
        return None, "public page not readable (%s)" % e
    for m in re.finditer(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        if isinstance(d, dict) and d.get("articleBody"):
            images = d.get("image") or []
            if isinstance(images, dict):
                images = [images]
            return {
                "text": d["articleBody"],
                "date": d.get("datePublished", ""),
                "author": (d.get("author") or {}).get("name", ""),
                "canonical": d.get("@id", ""),
                "images": [i.get("url") for i in images if isinstance(i, dict) and i.get("url")],
            }, ""
    return None, "the public page has no post data (the post may not be public)"


def resolve_short_links(text, led):
    """lnkd.in short links -> the address they point to (kept in the ledger)."""
    links = led.setdefault("links", {})
    for short in set(re.findall(r"https?://lnkd\.in/[A-Za-z0-9_-]+", text)):
        if short in links:
            continue
        try:
            page = http_get(short, timeout=20)
            m = re.search(r'data-tracking-control-name="external_url_click"[^>]*href="([^"]+)"', page)
            if m:
                links[short] = html.unescape(m.group(1))
        except Exception:
            pass
    return links


# ---------------------------------------------------------------- text

def clean_text(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text = re.sub(r"\n?…\s*more\s*$", "", text)
    lines = [l.rstrip() for l in text.split("\n")]
    text = "\n".join(lines).strip()
    text = HASHTAG_TAIL_RE.sub("", text).rstrip()   # the trailing hashtag block
    return re.sub(r"\n{3,}", "\n\n", text)


def _is_symbol(ch):
    cat = unicodedata.category(ch)
    return cat[0] in "SZC" or cat in ("Mn", "Me", "Po", "Pd") and ch in "•*·-–—:|" or ch in "️⃣‍"


def strip_decorations(s):
    """Drop emoji, bullets and leading hashtags around a line, keep its words."""
    s = s.strip()
    while True:
        before = s
        s = re.sub(r"^#️?⃣\s*", "", s)            # keycap #
        s = re.sub(r"^#[^\s#]+\s*:?\s+", "", s)               # leading hashtag
        while s and (_is_symbol(s[0]) or s[0] in "#"):
            s = s[1:].lstrip()
        while s and (unicodedata.category(s[-1])[0] in "SZC" or s[-1] in "️⃣‍"):
            s = s[:-1].rstrip()
        if s == before:
            break
    # mathematical bold/italic letters used as formatting -> plain letters
    return unicodedata.normalize("NFKC", s) if re.search(r"[\U0001D400-\U0001D7FF]", s) else s


def make_title(text):
    first = next((l for l in text.split("\n") if strip_decorations(l)), "")
    t = strip_decorations(first)
    if len(t) > TITLE_MAX:
        m = re.search(r"^(.{40,%d}?)(?:[.!?]|:)(?:\s|$)" % TITLE_MAX, t)
        if m:
            t = m.group(0).strip()
            if t.endswith(":"):
                t = t[:-1]
        else:
            cut = max(t.rfind(", ", 0, TITLE_MAX), t.rfind(" — ", 0, TITLE_MAX), t.rfind(": ", 0, TITLE_MAX))
            if cut >= 40:
                t = t[:cut]
            else:
                t = t[:TITLE_MAX].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    t = re.sub(r"[.:]$", "", t).strip()
    return plain_inline(t)


def plain_inline(s):
    """Text that survives Jekyll's markdownify unchanged."""
    s = s.replace("`", "'").replace("|", "/").replace("[", "(").replace("]", ")")
    s = s.replace("*", "").replace("<", "‹")
    return re.sub(r"\s+", " ", s).strip()


def short_url(url, links):
    target = links.get(url, url)
    shown = re.sub(r"^https?://(www\.)?", "", target).rstrip("/")
    return shown if len(shown) <= 48 else shown[:45] + "…"


def make_excerpt(text, title, links=None):
    """A plain one-paragraph teaser: the text that follows the title."""
    links = links or {}
    flat_title = re.sub(r"\s+", " ", title.rstrip("…"))
    kept = []
    for line in text.split("\n"):
        bare = URL_RE.sub("", line).strip()
        if URL_RE.search(line) and len(bare) < 40:
            continue                      # a line that only carries a link
        if bare:
            kept.append(line.strip())
    flat = re.sub(r"\s+", " ", " ".join(kept))
    flat = re.sub(r"(\d)[️]?⃣", r"\1.", flat)                    # keycap digits
    flat = "".join(c for c in flat if unicodedata.category(c) not in ("So", "Sk", "Mn", "Me", "Cf", "Cs", "Co"))

    def url_repl(m):
        url, trail = m.group(0), ""
        while url and url[-1] in ".,;:!?)\"'":
            trail = url[-1] + trail
            url = url[:-1]
        return short_url(url, links) + trail
    flat = URL_RE.sub(url_repl, flat)
    flat = re.sub(r"={3,}", " ", flat)
    flat = re.sub(r"(^|\s)[•*\-–]\s", " ", flat)
    flat = plain_inline(flat)
    flat = re.sub(r"\(\s*\)", "", flat)
    flat = re.sub(r"\s+([.,;:!?])", r"\1", flat)
    flat = re.sub(r"\s+", " ", flat).strip()

    pos = flat.find(flat_title[:60])
    rest = flat[pos + len(flat_title):] if 0 <= pos < 40 else flat
    rest = rest.lstrip(".:!?,;) ").strip()
    if rest and (rest[0].islower() or rest[0] in "(,;"):
        # the title stopped in the middle of a sentence: start at the next one
        m = re.search(r"[.!?]\s+(?=[^a-z\s])", rest)
        rest = rest[m.end():] if m else ""
    rest = rest.lstrip("#").strip()
    if len(rest) < 40:
        rest = flat.lstrip("#").strip()
    if len(rest) > EXCERPT_MAX:
        rest = rest[:EXCERPT_MAX].rsplit(" ", 1)[0].rstrip(",;:(") + "…"
    return rest


def slugify(title):
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    if len(s) > 70:
        s = s[:70].rsplit("-", 1)[0]
    return s or "post"


def guess_lang(text):
    words = re.findall(r"[a-zà-ÿ]+", text.lower())
    pt_words = {"não", "que", "para", "uma", "com", "os", "em", "do", "da", "é", "dos", "das", "foi", "são",
                "sobre", "pelo", "pela", "de", "no", "na", "um", "ao", "se", "mais", "como", "meu", "minha",
                "essa", "esse", "também", "ou", "nos", "já"}
    en_words = {"the", "and", "of", "to", "is", "in", "that", "for", "with", "on", "this", "it", "was", "are",
                "my", "we", "our", "have", "has", "be", "at", "by", "from", "an", "you"}
    pt = sum(w in pt_words for w in words)
    en = sum(w in en_words for w in words)
    return "pt" if pt > en else "en"


def linkify(escaped, links):
    def repl(m):
        url = html.unescape(m.group(0))
        trail = ""
        while url and url[-1] in ".,;:!?)\"'":
            if url[-1] == ")" and url.count("(") >= url.count(")"):
                break
            trail = url[-1] + trail
            url = url[:-1]
        target = links.get(url, url)
        shown = re.sub(r"^https?://(www\.)?", "", target).rstrip("/") if url in links else url
        if len(shown) > 64:
            shown = shown[:61] + "…"
        return '<a href="%s">%s</a>%s' % (html.escape(target, quote=True), html.escape(shown), html.escape(trail))
    return re.sub(r"https?://[^\s<>]+", repl, escaped)


def render_body(text, links, lang, images, origin_url):
    out = ['<div class="linkedin-post" lang="%s" markdown="0">' % lang]
    for para in re.split(r"\n\s*\n", text):
        lines = [linkify(html.escape(l, quote=False), links) for l in para.split("\n") if l.strip()]
        if lines:
            out.append("<p>" + "<br>\n".join(lines) + "</p>")
    for src, alt in images:
        out.append('<figure class="linkedin-post__image"><img src="%s" alt="%s" loading="lazy"></figure>'
                   % (src, html.escape(alt, quote=True)))
    out.append("</div>")
    out.append('<p class="linkedin-post__origin" markdown="0"><small>Originally posted on '
               '<a href="%s">LinkedIn</a>.</small></p>' % html.escape(origin_url, quote=True))
    body = "\n".join(out) + "\n"
    return body.replace("{", "&#123;").replace("}", "&#125;")   # nothing for Liquid to read


# ---------------------------------------------------------------- git

def git(*args, check=True):
    exe = "git"
    if os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop") and str(ROOT).startswith("/mnt/"):
        exe = shutil.which("git.exe") or "git"
    cmd = [exe, "-c", "safe.directory=*", "-c", "core.quotepath=off"] + list(args)
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise SystemExit("git %s failed:\n%s%s" % (" ".join(args), r.stdout, r.stderr))
    return r


def rel(p):
    return Path(p).resolve().relative_to(ROOT).as_posix()


def commit_and_push(paths, message, push=True):
    git("add", "--", *[rel(p) for p in paths])
    if git("diff", "--cached", "--quiet", check=False).returncode == 0:
        return "nothing to commit"
    git("commit", "-m", message)
    if not push:
        return "committed, not pushed"
    r = git("push", "origin", "HEAD", check=False)
    if r.returncode != 0:
        git("pull", "--rebase", "--autostash", "origin", "master", check=False)
        r = git("push", "origin", "HEAD", check=False)
    return "pushed" if r.returncode == 0 else "committed, PUSH FAILED: " + (r.stderr or r.stdout).strip()[-300:]


# ---------------------------------------------------------------- commands

def parse_date(value):
    v = value.strip().replace("Z", "+00:00")
    d = datetime.datetime.fromisoformat(v)
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d.astimezone(TZ)


def date_from_id(post_id):
    return datetime.datetime.fromtimestamp((int(post_id) >> 22) / 1000, datetime.timezone.utc).astimezone(TZ)


def cmd_add(a):
    led = load_ledger()
    ids = ids_from(a.url)
    if not ids:
        raise SystemExit("no LinkedIn post id in %r" % a.url)
    key, entry = find_entry(led, ids)
    if entry and not a.force:
        print(json.dumps({"status": "already_" + entry["status"], "entry": entry}, ensure_ascii=False))
        return
    url = normalise_url(a.url)
    pub, why = public_post(url)
    if pub and pub["author"] and pub["author"] != AUTHOR:
        raise SystemExit("refused: the public page says this post is by %r, not %s" % (pub["author"], AUTHOR))
    if a.text_file:
        text = Path(a.text_file).read_text(encoding="utf-8-sig")
    elif pub:
        text = pub["text"]
    else:
        raise SystemExit("refused: %s; give --text-file and --date" % why)
    text = clean_text(text)
    if len(text) < 40:
        raise SystemExit("refused: the post has almost no text of its own")
    if a.date:
        when = parse_date(a.date)
    elif pub and pub["date"]:
        when = parse_date(pub["date"])
    else:
        when = date_from_id(ids[0])
    canonical = (pub or {}).get("canonical") or url
    canonical = re.sub(r"^https://[a-z]{2}\.linkedin\.com/", "https://www.linkedin.com/", canonical)
    ids = list(dict.fromkeys(ids + ids_from(canonical)))
    title = plain_inline(a.title) if a.title else make_title(text)
    lang = a.lang or guess_lang(text)
    day = when.strftime("%Y-%m-%d")
    slug = slugify(title)
    existing = {p.name for p in POSTS.glob("*.md")}
    name = "%s-%s.md" % (day, slug)
    n = 2
    while name in existing and not a.force:
        name = "%s-%s-%d.md" % (day, slug, n)
        n += 1
    slug = name[11:-3]
    all_slugs = {p.name[11:-3] for p in POSTS.glob("*.md") if p.name != name}
    if slug in all_slugs:
        slug = "%s-%s" % (slug, day)
    links = resolve_short_links(text, led) if not a.no_resolve else led.get("links", {})

    written, images = [], []
    sources = list(a.image or [])
    if a.images == "all" and pub:
        sources += pub["images"]
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    for k, src in enumerate(sources, 1):
        if re.match(r"https?://", src):
            data = http_get(src, binary=True)
            ext = ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".gif" if data[:3] == b"GIF" else ".webp" if data[8:12] == b"WEBP" else ".jpg"
        else:
            data = Path(src).read_bytes()
            ext = Path(src).suffix.lower() or ".jpg"
        dest = IMG_DIR / ("%s-%s%s%s" % (day, slug[:50].rstrip("-"), "" if len(sources) == 1 else "-%d" % k, ext))
        dest.write_bytes(data)
        written.append(dest)
        alt = a.image_alt or "Image from the LinkedIn post"
        if len(sources) > 1:
            alt = "%s (image %d of %d)" % (alt.rstrip("."), k, len(sources))
        images.append(("/images/blog/" + dest.name, alt))

    front = [
        "---",
        "title: " + json.dumps(title, ensure_ascii=False),
        "date: " + when.strftime("%Y-%m-%d %H:%M:%S %z"),
        "permalink: /blog/%s/" % slug,
        "excerpt: " + json.dumps(make_excerpt(text, title, links), ensure_ascii=False),
        "lang: " + lang,
        "tags:",
        "  - linkedin",
        "linkedin_url: " + json.dumps(canonical),
    ]
    if images:
        front.append("image: " + json.dumps(images[0][0]))
    front.append("---")
    post_path = POSTS / name
    post_path.write_text("\n".join(front) + "\n" + render_body(text, links, lang, images, canonical),
                         encoding="utf-8", newline="\n")
    written.append(post_path)

    led["posts"][ids[0]] = {
        "status": "mirrored", "url": url, "canonical": canonical, "aliases": ids[1:],
        "date": when.isoformat(), "file": rel(post_path), "permalink": "/blog/%s/" % slug,
        "title": title, "lang": lang, "images": [i[0] for i in images],
        "added_at": datetime.datetime.now(TZ).isoformat(timespec="seconds"),
    }
    save_ledger(led)
    written.append(LEDGER)
    result = "written"
    if not a.no_commit:
        result = commit_and_push(written, "Blog: mirror LinkedIn post of %s (%s)" % (day, slug), push=not a.no_push)
    print(json.dumps({"status": "mirrored", "git": result, "file": rel(post_path), "title": title,
                      "page": "https://ruanchaves.github.io/blog/%s/" % slug,
                      "source": "public page" if (pub and not a.text_file) else "text file",
                      "note": "" if pub else why}, ensure_ascii=False))


def cmd_skip(a):
    led = load_ledger()
    ids = ids_from(a.url)
    if not ids:
        raise SystemExit("no LinkedIn post id in %r" % a.url)
    key, entry = find_entry(led, ids)
    if entry:
        print(json.dumps({"status": "already_" + entry["status"]}))
        return
    led["posts"][ids[0]] = {"status": "skipped", "url": normalise_url(a.url), "aliases": ids[1:],
                            "reason": a.reason, "date": date_from_id(ids[0]).isoformat(),
                            "added_at": datetime.datetime.now(TZ).isoformat(timespec="seconds")}
    save_ledger(led)
    result = "written"
    if not a.no_commit:
        result = commit_and_push([LEDGER], "Blog: note a LinkedIn post left out of the mirror", push=not a.no_push)
    print(json.dumps({"status": "skipped", "git": result}))


def cmd_check(a):
    led = load_ledger()
    out = []
    for url in a.url:
        key, entry = find_entry(led, ids_from(url))
        out.append({"url": url, "state": entry["status"] if entry else "new",
                    "page": entry.get("permalink", "") if entry else ""})
    print(json.dumps(out, ensure_ascii=False, indent=1))


def cmd_list(a):
    led = load_ledger()
    rows = sorted(led["posts"].values(), key=lambda e: e.get("date", ""), reverse=True)
    for e in rows:
        print("%s  %-8s  %s" % (e.get("date", "")[:10], e["status"], e.get("title") or e.get("reason", "")))
    print("%d mirrored, %d left out" % (sum(e["status"] == "mirrored" for e in rows),
                                        sum(e["status"] == "skipped" for e in rows)))


def cmd_push(a):
    led = load_ledger()
    paths = [LEDGER] + [ROOT / e["file"] for e in led["posts"].values() if e.get("file")]
    paths += [ROOT / i.lstrip("/") for e in led["posts"].values() for i in e.get("images", [])]
    print(commit_and_push([p for p in paths if Path(p).exists()], a.message or "Blog: mirror LinkedIn posts"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--url", required=True)
    p.add_argument("--text-file")
    p.add_argument("--date")
    p.add_argument("--title")
    p.add_argument("--lang", choices=["en", "pt"])
    p.add_argument("--image", action="append")
    p.add_argument("--images", choices=["all", "none"], default="none")
    p.add_argument("--image-alt")
    p.add_argument("--no-commit", action="store_true")
    p.add_argument("--no-push", action="store_true")
    p.add_argument("--no-resolve", action="store_true")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_add)
    p = sub.add_parser("skip")
    p.add_argument("--url", required=True)
    p.add_argument("--reason", required=True)
    p.add_argument("--no-commit", action="store_true")
    p.add_argument("--no-push", action="store_true")
    p.set_defaults(fn=cmd_skip)
    p = sub.add_parser("check")
    p.add_argument("--url", action="append", required=True)
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("list")
    p.set_defaults(fn=cmd_list)
    p = sub.add_parser("push")
    p.add_argument("--message")
    p.set_defaults(fn=cmd_push)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
