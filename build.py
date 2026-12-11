#!/usr/bin/env python3
"""Static site generator for castlebridgemedia.com.

Reads data/*.json and writes plain HTML pages into this folder, using the
clean URLs (/publishing/, /books/<title>/, /podcasts/); old Wix addresses redirect (see _redirects) so
existing links keep working. Standard library only:

    python3 build.py
"""
import html
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")

SITE_NAME = "Castle Bridge Media"
# Public address of the site, used for link previews (Messages, social media). Change when the domain moves.
SITE_URL = "https://castlebridgemedia.com/"
EMAIL = "castlebridgemedia@gmail.com"
# Bookshop.org affiliate program: links are bookshop.org/a/<id>/<ISBN-13>. A book gets a Bookshop button
# once its print ISBN-13 is set as "isbn" in data/books.json.
BOOKSHOP_AFFILIATE_ID = "132364"
PRIVACY_UPDATED = "December 1, 2026"
LOCATION = "Denver, Colorado"
QUERY_URL = "https://querymanager.com/query/castlebridgemedia"
# Contact form on the About page. It is the site's own form, but it submits into this Google Form, so
# responses keep arriving in Google Forms. If questions change in the Google Form, update the entry IDs
# below (each question's "entry.NNN" name, found in the form's page source).
CONTACT_FORM_ID = "1FAIpQLScX1vA_yh5uRhqAtEUQaZr4XKNi3TOSDFKN7zIhJB8e6YKW4A"
CONTACT_FIELDS = {"name": "entry.2005620554", "email": "entry.1045781291",
                  "subject": "entry.1166974658", "message": "entry.839337160"}
SOCIAL = [
    ("Amazon", "https://www.amazon.com/s?k=Castle+Bridge+Media&i=digital-text&ref=nb_sb_noss_2"),
    ("Facebook", "https://www.facebook.com/castlebridgemedia/"),
    ("Instagram", "https://www.instagram.com/castle_bridge_media_publisher/"),
    ("Threads", "https://www.threads.com/@castle_bridge_media_publisher"),
]
NAV = [
    ("Publishing", "publishing/"),
    ("Podcasts", "podcasts/"),
    ("Data", "data/"),
    ("About", "about/"),
]
PODCAST_FEED = "https://www.spreaker.com/show/4268760/episodes/feed"
PODCAST_SHOW_URL = "https://www.spreaker.com/podcast/castle-of-horror-podcast--4268760"
PODCAST_SHOW_ID = 4268760
PODCAST_EPISODES = 30  # how many recent episodes to list on the page


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


esc = html.escape


# ---------------------------------------------------------------- HTML cleanup
class Sanitizer(HTMLParser):
    """Keep simple semantic markup from the Wix rich text, drop inline styling."""

    KEEP = {"p", "br", "strong", "b", "em", "i", "a", "ul", "ol", "li", "h3", "h4", "blockquote", "cite"}
    VOID = {"br"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.KEEP:
            return
        if tag == "a":
            href = dict(attrs).get("href", "")
            ext = href.startswith("http")
            self.out.append('<a href="%s"%s>' % (esc(href), ' target="_blank" rel="noopener"' if ext else ""))
        elif tag in self.VOID:
            self.out.append("<%s>" % tag)
        else:
            self.out.append("<%s>" % tag)

    def handle_endtag(self, tag):
        if tag in self.KEEP and tag not in self.VOID:
            self.out.append("</%s>" % tag)

    def handle_data(self, data):
        self.out.append(esc(data.replace("\xa0", " "), quote=False))


def clean_html(raw):
    s = Sanitizer()
    s.feed(raw)
    s.close()
    out = "".join(s.out)
    out = re.sub(r"<p>(\s|<br>)*</p>", "", out)
    out = re.sub(r"(<br>\s*){3,}", "<br><br>", out)
    out = re.sub(r"<p>(\s|<br>)+", "<p>", out)
    out = re.sub(r"(\s|<br>)+</p>", "</p>", out)
    return out.strip()


def split_title(name):
    """'Kudzu by Artemis Fey Collins' -> ('Kudzu', 'Artemis Fey Collins')."""
    m = re.match(r"^(.*?)\s+by\s+(.+)$", name)
    if m:
        return m.group(1), m.group(2)
    return name, ""


BUY_PHRASE = re.compile(
    r"(?i)^\W*(on sale|order|pre-?order|available|get your copy|pick up|link to buy|click here|buy|read sample|now)\b")
# Short names used in book titles -> author page slugs.
AUTHOR_ALIASES = {
    "Henderson": "jason-henderson",
    "Yo": "in-churl-yo",
    "Josh Speero": "josh-spero",
    "Bruce Wright": "bruce-lanier-wright",
    "R.L. Wilburn": "rich-wilburn",
}


def strip_empty(h):
    prev = None
    while prev != h:
        prev = h
        h = re.sub(r"<(strong|b|em|i|u|span)\b[^>]*>(\s|&nbsp;)*</\1>", "", h)
    return h


ATTR_ALONE = re.compile(r"^\s*(?:<strong>\s*)?(?:--|—|―|–)\s*(?=(?:<[a-z]+>)*[A-Z]|on )")
ATTR_TAIL = re.compile(r"(?:(?<=[.!?”\"’…])|(?<=</em>))\s*(?:<br>\s*)?(?:<strong>\s*)?(?:--|—|―|–|-)\s*(?=(?:<[a-z]+>)*[A-Z]|on )((?:(?!<br>\s*<br>).){2,420})$", re.S)


def style_quotes(body):
    """Italicize attributed quotes ("…" -- Name) and set the attribution on its own line."""
    def clean_attr(a):
        a = re.sub(r"</?strong>|<br>", "", a).strip()
        a = re.sub(r"^(?:--|—|―|–|-)\s*", "", a)
        return '<span class="attribution">— %s</span>' % a.strip()

    def as_quote(q):
        q = re.sub(r"</?em>", "", q).strip()
        q = re.sub(r"(<br>\s*)+$", "", q).strip()
        if not re.sub(r"<[^>]+>", "", q).strip():
            return q
        # consistent curly quotation marks around every quote
        q = re.sub(r'^(?:\s|&nbsp;)*["“”]+\s*', "", q)
        q = re.sub(r'\s*["“”]+(?:\s|&nbsp;)*$', "", q)
        return '<em class="quote">“%s”</em>' % q

    paras = re.findall(r"<p>(.*?)</p>", body, re.S)
    if not paras:
        return body
    chunks = []  # [para index, text]
    for i, ptext in enumerate(paras):
        open_tags = ""
        for c in re.split(r"(?:<br>\s*)+(?!\s*(?:<strong>\s*)?(?:--|—|―|–))", ptext):
            c = open_tags + c
            open_tags = ""
            for t in ("strong", "em"):
                if c.count("<%s>" % t) > c.count("</%s>" % t):
                    c += "</%s>" % t
                    open_tags += "<%s>" % t
            chunks.append([i, c])
    for k, (i, c) in enumerate(chunks):
        text = re.sub(r"<[^>]+>", "", c)
        if ATTR_ALONE.match(c) and len(text) < 420:
            chunks[k][1] = clean_attr(c)
            j = k - 1
            while j >= 0 and not re.sub(r"<[^>]+>", "", chunks[j][1]).strip():
                j -= 1
            if j >= 0 and "attribution" not in chunks[j][1]:
                chunks[j][1] = as_quote(chunks[j][1])
            continue
        m = ATTR_TAIL.search(c)
        if m and len(re.sub(r"<[^>]+>", "", c[:m.start()]).strip()) > 15:
            chunks[k][1] = as_quote(c[:m.start()]) + clean_attr(c[m.start():])
    out, cur = [], None
    for i, c in chunks:
        if i != cur:
            out.append([c]); cur = i
        else:
            out[-1].append(c)
    # one paragraph per quote / passage so spacing is even
    return "".join("<p>%s</p>" % x.strip() for group in out for x in group if re.sub(r"<br>|\s|&nbsp;", "", x))


SMALL_WORDS = {"a", "an", "the", "and", "but", "or", "for", "nor", "on", "at", "to", "from", "by", "of", "in", "with"}


def title_case(text):
    words = text.lower().split(" ")
    out = []
    for i, w in enumerate(words):
        if i and i < len(words) - 1 and w in SMALL_WORDS:
            out.append(w)
        else:
            out.append(re.sub(r"^([^a-z]*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), w))
    return re.sub(r"—([a-z])", lambda m: "—" + m.group(1).upper(), " ".join(out))


def tidy_description(body):
    """Consistent formatting: section headings, em dashes, spacing."""
    body = body.replace("&nbsp;", " ")
    body = re.sub(r"[ \t]{2,}", " ", body)

    def text_dashes(m):  # "--" between words becomes an em dash (attributions were handled already)
        t = re.sub(r"\s*--\s*", "—", m.group(0))
        return re.sub(r"(?<=\S)\s+[-–—]\s+(?=[^\s<])", "—", t)   # spaced hyphen/en/em dash -> em dash
    body = re.sub(r">[^<]+<", text_dashes, body)

    def heading(m):
        inner = m.group(1).strip()
        text = re.sub(r"<[^>]+>", "", inner).strip()
        bare = re.sub(r"</?(?:strong|em|b|i)>", "", inner).strip()
        if re.fullmatch(r"(?i)about the author:?", text):
            return '<h3 class="desc-head">About the Author</h3>'
        whole_bold = re.fullmatch(r"(?:<em>)?<strong>.*</strong>(?:</em>)?[.:!]?", inner, re.S) is not None
        caps = len(text) > 8 and text == text.upper() and re.search(r"[A-Z]{4}", text)
        if text and len(text) <= 90 and "class=" not in inner and (whole_bold or caps):
            t = title_case(text) if caps else re.sub(r"\b([A-Z])([A-Z]{2,})\b", lambda w: w.group(1) + w.group(2).lower(), text)
            return '<h3 class="desc-head">%s</h3>' % html.escape(t.rstrip(":").rstrip(".") if t.endswith(":") or (whole_bold and t.endswith(".") and t.count(".") == 1) else t, quote=False)
        if whole_bold and len(text) > 90:   # long bold intros read as normal text
            return "<p>%s</p>" % re.sub(r"</?strong>", "", inner)
        return m.group(0)
    body = re.sub(r"<p>(.*?)</p>", heading, body, flags=re.S)
    # headings with nothing after them are closing taglines: one italic line instead
    m = re.search(r'(?:<h3 class="desc-head">[^<]*</h3>\s*)+$', body)
    if m:
        lines = re.findall(r'<h3 class="desc-head">([^<]*)</h3>', m.group(0))
        body = body[:m.start()] + '<p class="tagline"><em>%s</em></p>' % " ".join(
            l if l.endswith(("!", "?", ".", "…")) else l + "." for l in lines)
    return re.sub(r"<p>(?:\s|<strong>|</strong>|<em>|</em>|<br>)*</p>", "", body)


def praise_last(body, title):
    """Gather reviewer quotes into one "Praise for <title>" section after the description
    (before an About the Author section, if there is one)."""
    blocks = re.findall(r'<h3 class="desc-head">.*?</h3>|<p[^>]*>.*?</p>', body, re.S)
    if "".join(blocks) != re.sub(r"\s+(?=<)", "", body).replace("\n", ""):
        blocks = re.findall(r'<h3 class="desc-head">.*?</h3>|<p[^>]*>.*?</p>', body, re.S)
    # a quote paragraph followed by an attribution-only paragraph is one blurb
    merged = []
    for blk in blocks:
        if (merged and re.fullmatch(r'<p><span class="attribution">.*?</span></p>', blk.strip(), re.S)
                and 'class="quote"' in merged[-1] and 'class="attribution"' not in merged[-1]):
            merged[-1] = merged[-1][:-4] + re.sub(r"^<p>|</p>$", "", blk.strip()) + "</p>"
        else:
            merged.append(blk)
    blocks = merged
    praise, rest = [], []
    for blk in blocks:
        is_blurb = 'class="quote"' in blk and 'class="attribution"' in blk and not re.search(r'class="attribution">— on ', blk)
        is_praise_head = blk.startswith("<h3") and re.search(r"(?i)praise", re.sub(r"<[^>]+>", "", blk))
        if is_blurb:
            praise.append(blk)
        elif not is_praise_head:
            rest.append(blk)
    if not praise:
        return body

    def plain_text(x):
        return re.sub(r"\W+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip().lower()
    quotes = [(plain_text(re.search(r'class="quote">(.*?)</em>', b, re.S).group(1)),
               plain_text(re.search(r'class="attribution">(.*?)</span>', b, re.S).group(1)).split(" author")[0])
              for b in praise]
    # drop a short excerpt when the same reviewer's full quote is also shown
    praise = [b for i, b in enumerate(praise)
              if not any(j != i and quotes[i][1] == quotes[j][1] and quotes[i][0] in quotes[j][0]
                         and len(quotes[i][0]) < len(quotes[j][0]) for j in range(len(praise)))]
    head = '<h3 class="desc-head praise-head">Praise for <cite>%s</cite></h3>' % html.escape(title, quote=False)
    at = next((i for i, blk in enumerate(rest)
               if re.match(r"(?i)about the author", re.sub(r"<[^>]+>", "", blk).strip())), len(rest))
    return "".join(rest[:at] + [head] + praise + rest[at:])


def opening_line(body, title):
    """An opening headline becomes a short italic lead line, or is dropped when it only
    welcomes the reader or repeats the title. Section headings further down are kept."""
    m = re.match(r'\s*<h3 class="desc-head">(.*?)</h3>', body, re.S)
    if not m or "praise-head" in m.group(0):
        return body
    text = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
    rest = body[m.end():]
    if re.match(r"(?i)welcome (back )?to\b", text) or title.lower().endswith(text.lower().rstrip(".!")):
        return rest
    if not text.endswith((".", "!", "?", "…")):
        text += "."
    return '<p class="lead-line"><em>%s</em></p>' % html.escape(text, quote=False) + rest


def prepare_book(b, author_slugs):
    """Pull the store links out of the description into proper buttons."""
    desc = b["description_html"]
    note = None

    def drop_buy_link(m):
        nonlocal note
        text = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).replace("\xa0", " ").strip()
        if not BUY_PHRASE.match(text):
            return m.group(0)
        d = re.search(r"((?:Releases|Coming)[^.<]*\d{4})", text)
        if d:
            note = d.group(1)
        return ""

    desc = re.sub(r"<a\b([^>]*)>(.*?)</a>", drop_buy_link, desc, flags=re.S)
    desc = strip_empty(desc)
    body = clean_html(desc)
    # Leftover lead-in such as "On Sale October 13, 2020." or "On Sale NOW!"
    body = re.sub(r"^<p>\s*(<strong>)?\s*(On Sale|Available)[^<]{0,40}(</strong>)?\s*(<br>\s*)*", "<p>", body)
    body = strip_empty(body)
    body = re.sub(r"^<p>(\s|<br>)*", "<p>", body)
    body = re.sub(r"<p>(\s|<br>)*</p>", "", body).strip()
    # A short first paragraph that is only a call to buy (split across tags on the old site).
    m = re.match(r"<p>(.*?)</p>", body, re.S)
    if m:
        t = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        if len(t) < 60 and re.search(r"(?i)\b(order|on sale|get your copy|pick up|available now|buy|now)\b", t):
            body = body[m.end():].strip()

    body = tidy_description(style_quotes(body))
    body = praise_last(body, split_title(b["name"])[0])
    body = opening_line(body, split_title(b["name"])[0])
    buy, sample = None, None
    for link in b["links"]:
        if "read.amazon.com" in link["href"] or "SAMPLE" in link["text"].upper():
            sample = sample or link["href"]
        else:
            buy = buy or link["href"]
    # Kindle "Read a sample" link built from the book's Amazon ID (pre-orders have no sample yet).
    if not sample and buy and "pre" not in (b.get("ribbon") or "").lower():
        asin = re.search(r"/(?:dp|gp/product|d)/(B0[A-Z0-9]{8})", buy)
        if asin:
            sample = "https://read.amazon.com/sample/%s?clientId=share" % asin.group(1)
    title, author = split_title(b["name"])
    authors = []
    for part in re.split(r"(\s*&\s*|\s+and\s+|,\s*)", author) if author else []:
        if re.fullmatch(r"\s*&\s*|\s+and\s+|,\s*", part):
            authors.append((part, None, True))
            continue
        slug = AUTHOR_ALIASES.get(part) or re.sub(r"[^a-z0-9]+", "-", part.lower()).strip("-")
        authors.append((part, slug if slug in author_slugs else None, False))
    url_slug = re.sub(r"[^a-z0-9]+", "-", title.lower().replace("’", "").replace("'", "").replace("&", "and")).strip("-")
    return dict(b, url_slug=url_slug, title=title, author=author, authors=authors, body=body,
                buy=buy, sample=sample, note=note)



# ---------------------------------------------------------------- podcast feed
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"


def plain(text):
    text = re.sub(r"<br\s*/?>|</p>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text))).strip()


def linkify(escaped):
    return re.sub(r"(https?://[^\s,<]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', escaped)


def write_episode_index(items):
    """Every episode in the feed, for the search box on /podcasts (loaded only when someone searches)."""
    rows = []
    for it in items:
        enc = it.find("enclosure")
        img = it.find(ITUNES + "image")
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate"))
            date, iso = dt.strftime("%b %-d, %Y"), dt.strftime("%Y-%m-%d")
        except Exception:
            date, iso = "", ""
        secs = int(it.findtext(ITUNES + "duration") or 0)
        link = it.findtext("link") or ""
        m = re.search(r"--(\d+)$", link)
        rows.append({
            "id": int(m.group(1)) if m else 0,
            "t": (it.findtext("title") or "").strip(),
            "d": date, "o": iso,
            "m": round(secs / 60) if secs else 0,
            "s": plain(it.findtext("description")),
            "a": enc.get("url") if enc is not None else "",
            "l": it.findtext("link") or "",
            "i": img.get("href") if img is not None else "",
        })
    rows += older_episodes({r["id"] for r in rows if r["id"]})
    rows.sort(key=lambda r: r["o"], reverse=True)
    os.makedirs(os.path.join(ROOT, "podcasts"), exist_ok=True)
    with open(os.path.join(ROOT, "podcasts", "episodes.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    years = [r["o"][:4] for r in rows if r["o"]]
    return len(rows), (min(years) if years else "")


def spreaker_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "castlebridgemedia-site-build"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["response"]


def older_episodes(have_ids):
    """The RSS feed stops at the newest 1,000 episodes. Fetch the rest from Spreaker's public API.

    Older episodes don't change, so their details are kept in data/podcast_archive.json and only
    episodes not already saved there are downloaded.
    """
    cache_path = os.path.join(DATA, "podcast_archive.json")
    cache = {}
    if os.path.exists(cache_path):
        cache = {r["id"]: r for r in load("podcast_archive.json")}
    try:
        listed, url = [], "https://api.spreaker.com/v2/shows/%s/episodes?limit=100" % PODCAST_SHOW_ID
        while url:
            page = spreaker_get(url)
            listed += page["items"]
            url = page.get("next_url")
        for ep in listed:
            eid = ep["episode_id"]
            if eid in have_ids or eid in cache:
                continue
            full = spreaker_get("https://api.spreaker.com/v2/episodes/%d" % eid)["episode"]
            dt = __import__("datetime").datetime.strptime(ep["published_at"], "%Y-%m-%d %H:%M:%S")
            cache[eid] = {
                "id": eid, "t": ep["title"].strip(),
                "d": dt.strftime("%b %-d, %Y"), "o": dt.strftime("%Y-%m-%d"),
                "m": round((ep.get("duration") or 0) / 60000),
                "s": plain(full.get("description")),
                "a": ep.get("download_url") or "",
                "l": ep.get("site_url") or "",
                "i": ep.get("image_url") or "",
            }
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(sorted(cache.values(), key=lambda r: r["o"]), f, indent=0, ensure_ascii=False)
    except Exception as e:
        print("Spreaker API unavailable (%s); using saved older episodes" % e)
    return [r for eid, r in cache.items() if eid not in have_ids]


def fetch_podcast():
    """Read the Spreaker RSS feed and cache the newest episodes in data/podcast.json.

    If the feed can't be reached, the last cached copy is used, so the build never fails on it.
    """
    cache = os.path.join(DATA, "podcast.json")
    try:
        req = urllib.request.Request(PODCAST_FEED, headers={"User-Agent": "castlebridgemedia-site-build"})
        with urllib.request.urlopen(req, timeout=60) as r:
            ch = ET.fromstring(r.read()).find("channel")
    except Exception as e:  # network down, feed moved, bad XML...
        print("Podcast feed unavailable (%s); using cached data/podcast.json" % e)
        return load("podcast.json") if os.path.exists(cache) else None

    img = ch.find(ITUNES + "image")
    show = {
        "title": ch.findtext("title"),
        "description": plain((ch.findtext("description") or "").split("Become a supporter")[0]),
        "image": img.get("href") if img is not None else ch.findtext("image/url"),
        "count": 0,
        "since": "",
        "episodes": [],
    }
    show["count"], show["since"] = write_episode_index(ch.findall("item"))
    for it in ch.findall("item")[:PODCAST_EPISODES]:
        enc = it.find("enclosure")
        try:
            date = parsedate_to_datetime(it.findtext("pubDate")).strftime("%B %-d, %Y")
        except Exception:
            date = ""
        secs = int(it.findtext(ITUNES + "duration") or 0)
        summary = plain(it.findtext("description"))
        if len(summary) > 320:
            summary = summary[:320].rsplit(" ", 1)[0] + "…"
        show["episodes"].append({
            "title": (it.findtext("title") or "").strip(),
            "date": date,
            "duration": "%d min" % round(secs / 60) if secs else "",
            "summary": summary,
            "audio": enc.get("url") if enc is not None else None,
            "link": it.findtext("link"),
            "image": (it.find(ITUNES + "image").get("href") if it.find(ITUNES + "image") is not None else None),
        })
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(show, f, indent=1, ensure_ascii=False)
    return show


# ---------------------------------------------------------------- brand copy
TAGLINE = "Castle Bridge Media connects stories, data and the people who love them."
PILLARS = [
    ("Publishing", "publishing/",
     "We publish horror, mystery, fantasy and thriller fiction, plus nonfiction, for adults and young readers, "
     "with the close editorial attention only a small press can give.", "Browse the books"),
    ("Podcasts", "podcasts/",
     "We produce podcasts about entertainment and the people who create it: conversations for fans "
     "who want to go deeper into what they watch, read and play.", "Listen now"),
    ("Data", "data/",
     "We build data-driven websites and tools that help people understand culture and entertainment: "
     "what audiences are discovering, rediscovering and talking about, and why. Our sites gather public "
     "data, turn it into clear, sourced stories, and keep themselves up to date every day.", "See our data sites"),
]
GUIDES = ("We're curious about why stories last. We champion our authors, give our guests room to talk, "
          "and show our sources. Everything we make is for readers, listeners and fans first.")

YEAR = __import__("datetime").date.today().year
# Genre filters on the Publishing page, in display order. Each book's genres live in data/books.json.
GENRES = ["Horror", "Thrillers", "Mystery", "Fantasy", "Science Fiction", "Anthologies",
          "Literary Fiction", "Film & Pop Culture", "Young Readers"]


def genre_slug(g):
    return re.sub(r"[^a-z0-9]+", "-", g.lower()).strip("-")
NOW_PLAYING = ""  # latest podcast episode title, set in build()
SITEMAP = []      # every indexable page URL, collected as pages are written


def trim_description(text, limit=158):
    """Meta descriptions: about one sentence, cut at a word boundary."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:-—") + "…"


def thumb(path, folder):
    """Smaller copy of a cover or author photo for lists, if one has been generated (tools/make-thumbnails.py)."""
    t = path.replace(folder + "/", folder + "/thumbs/", 1)
    t = t if os.path.exists(os.path.join(ROOT, t)) else path
    # A short content hash in the address, so browsers fetch a replaced photo or cover at once
    # instead of keeping their cached copy (images are cached for a week, see _headers).
    f = os.path.join(ROOT, t)
    if os.path.exists(f):
        import hashlib
        with open(f, "rb") as fh:
            t += "?v=" + hashlib.md5(fh.read()).hexdigest()[:8]
    return t


ORG = {"@type": "Organization", "@id": SITE_URL + "#org", "name": SITE_NAME, "url": SITE_URL,
       "logo": SITE_URL + "images/icon-512.png", "email": EMAIL,
       "address": {"@type": "PostalAddress", "addressLocality": "Denver", "addressRegion": "CO", "addressCountry": "US"},
       "sameAs": [u for n, u in SOCIAL if "amazon.com/s?" not in u]}


def _asset_version():
    """Short fingerprint of the CSS and JS, so browsers fetch new copies after a change."""
    import hashlib
    h = hashlib.sha1()
    for f in ("css/style.css", "js/site.js", "images/logo.png", "images/favicon.png", "images/hero-collage.jpg",
              "images/og-image.png", "images/apple-touch-icon.png", "favicon.ico"):
        with open(os.path.join(ROOT, f), "rb") as fh:
            h.update(fh.read())
    return h.hexdigest()[:8]


ASSET_VERSION = _asset_version()


# ---------------------------------------------------------------- layout
def page(path, title, body, depth, active="", description="", og_image=None, filename="index.html",
         og_type="website", jsonld=None, noindex=False):
    # depth=None means root-absolute links (for 404.html, served at any path).
    up = "/" if depth is None else "../" * depth
    nav = "".join(
        '<a href="%s%s"%s>%s</a>' % (up, href, ' aria-current="page"' if label == active else "", label)
        for label, href in NAV
    )
    social = "".join(
        '<li><a href="%s" target="_blank" rel="noopener">%s</a></li>' % (esc(u), esc(n)) for n, u in SOCIAL
    )
    full_title = esc(title + " · " + SITE_NAME if title != SITE_NAME else SITE_NAME + " · Stories, data and the people who love them")
    meta_desc = esc(trim_description(description or TAGLINE))
    page_url = SITE_URL + (path + "/" if path else "")
    if not noindex:
        SITEMAP.append(page_url)
    seo = ['<meta property="og:type" content="%s">' % og_type, '<meta property="og:locale" content="en_US">',
           '<link rel="alternate" type="application/rss+xml" title="Castle of Horror Podcast" href="%s">' % PODCAST_FEED]
    seo.append('<meta name="robots" content="noindex">' if noindex else '<link rel="canonical" href="%s">' % page_url)
    for block in jsonld or []:
        seo.append('<script type="application/ld+json">%s</script>'
                   % json.dumps(block, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    seo = "\n".join(seo)
    og_img = SITE_URL + (og_image or "images/og-image.png?v=" + ASSET_VERSION)
    og = ('<meta property="og:image" content="%s">\n<meta property="og:url" content="%s">\n'
          '<meta name="twitter:card" content="summary_large_image">' % (og_img, SITE_URL + (path + "/" if path else "")))
    ticker = ""
    if NOW_PLAYING:
        ticker = ('<div class="ticker"><div class="wrap"><span class="ticker-label">On the air</span>'
                  '<a href="%spodcasts/">%s</a></div></div>' % (up, esc(NOW_PLAYING)))
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{full_title}</title>
<meta name="description" content="{meta_desc}">
<meta property="og:title" content="{full_title}">
<meta property="og:description" content="{meta_desc}">
<meta property="og:site_name" content="{SITE_NAME}">
{og}
{seo}
<meta name="theme-color" content="#16130f">
<link rel="icon" href="{up}favicon.ico?v={ASSET_VERSION}" sizes="any">
<link rel="icon" href="{up}images/favicon.png?v={ASSET_VERSION}" type="image/png" sizes="32x32">
<link rel="icon" href="{up}images/icon-192.png?v={ASSET_VERSION}" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="{up}images/apple-touch-icon.png?v={ASSET_VERSION}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Gloock&family=IBM+Plex+Mono:wght@400;500&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}css/style.css?v={ASSET_VERSION}">
<script src="{up}js/site.js?v={ASSET_VERSION}" defer></script>
</head>
<body id="top">
<a class="skip" href="#main">Skip to content</a>
{ticker}
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{up}">
      <img src="{up}images/logo.png?v={ASSET_VERSION}" alt="" width="37" height="44">
      <span>Castle Bridge Media</span>
    </a>
    <button class="menu-toggle" type="button" aria-expanded="false" aria-controls="site-nav">Menu</button>
    <nav class="site-nav" id="site-nav" aria-label="Main">{nav}</nav>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div class="footer-brand">
      <a class="brand" href="{up}"><img src="{up}images/logo.png?v={ASSET_VERSION}" alt="" width="37" height="44"><span>Castle Bridge Media</span></a>
      <p>{esc(TAGLINE)}</p>
    </div>
    <div>
      <h2>Publishing</h2>
      <ul>
        <li><a href="{up}publishing/">All books</a></li>
        <li><a href="{up}castling-books/">Castling Books</a></li>
        <li><a href="{up}authors/">Authors</a></li>
        <li><a href="{up}submissions/">Submissions</a></li>
      </ul>
    </div>
    <div>
      <h2>Podcasts &amp; Data</h2>
      <ul>
        <li><a href="{up}podcasts/">Castle of Horror Podcast</a></li>
        <li><a href="{up}data/">Data sites</a></li>
        <li><a href="{up}about/">About us</a></li>
        <li><a href="mailto:{EMAIL}">{EMAIL}</a></li>
      </ul>
    </div>
    <div>
      <h2>Follow</h2>
      <ul>{social}</ul>
    </div>
  </div>
  <div class="wrap footer-base">
    <span>© {YEAR} Castle Bridge Media · {LOCATION} · <a href="{up}privacy/">Privacy</a></span>
  </div>
</footer>
<a class="to-top" href="#top" aria-label="Back to top"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M9 15V3M3.5 8.5 9 3l5.5 5.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
</body>
</html>
"""
    out = os.path.join(ROOT, path, filename)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)


def page_head(eyebrow, title, lede="", extra=""):
    lede_html = '<p class="lede">%s</p>' % lede if lede else ""
    return ('<header class="page-head wrap"><p class="label">%s</p><h1>%s</h1>%s%s</header>'
            % (esc(eyebrow), esc(title), lede_html, extra))


def books_subnav(up, active):
    items = [("All books", "publishing/"), ("Castling Books", "castling-books/"),
             ("Authors", "authors/"), ("Submissions", "submissions/")]
    return '<nav class="subnav" aria-label="Publishing">%s</nav>' % "".join(
        '<a href="%s%s"%s>%s</a>' % (up, h, ' aria-current="page"' if l == active else "", l) for l, h in items)


def badge_text(b):
    """Only pre-order notices are shown as a sticker; "On Sale Now" ribbons from the old site are dropped."""
    r = (b.get("ribbon") or "").strip()
    return r.rstrip("!") if "pre" in r.lower() else ""


def book_card(b, up, eager=False):
    ribbon = '<span class="badge">%s</span>' % esc(badge_text(b)) if badge_text(b) else ""
    return (
        '<li class="book-card" data-genres="%s"><a href="%sbooks/%s/">'
        '<span class="cover"><img src="%s%s" alt="" loading="%s" width="400" height="600">%s</span>'
        '<span class="book-title">%s</span><span class="book-author">%s</span></a></li>'
        % (" ".join(genre_slug(g) for g in b.get("genres", [])), up, b["url_slug"], up, thumb(b["cover"], "images/covers"),
           "eager" if eager else "lazy", ribbon, esc(b["title"]), esc(b["author"]))
    )


def grid(books, up, extra_class="", eager=0, castling=()):
    cards = "".join(book_card(b, up, i < eager) for i, b in enumerate(books))
    return '<ul class="book-grid %s">%s</ul>' % (extra_class, cards)


def episode_html(e, heading="h3"):
    meta = " · ".join(x for x in (e["date"], e["duration"]) if x)
    audio = ('<audio controls preload="none" src="%s"></audio>' % esc(e["audio"])) if e["audio"] else ""
    more = (' <a href="%s" target="_blank" rel="noopener">Episode page</a>' % esc(e["link"])) if e["link"] else ""
    return ('<%s class="episode-title">%s</%s><p class="meta">%s</p>%s<p class="episode-summary">%s%s</p>'
            % (heading, esc(e["title"]), heading, esc(meta), audio, esc(e["summary"]), more))


def project_card(p, up=""):
    host = re.sub(r"^https?://(www\.)?", "", p["url"]).rstrip("/")
    src = p.get("image") or ""
    if src and not src.startswith("http"):
        src = up + src
    img = ('<img src="%s" alt="" loading="lazy" width="1200" height="630">' % esc(src)) if src else ""
    desc = '<p>%s</p>' % esc(p["description"]) if p.get("description") else ""
    return ('<li class="project-card"><a href="%s" target="_blank" rel="noopener">%s'
            '<span class="project-host">%s</span><h3>%s</h3>%s<span class="arrow">Visit site →</span></a></li>'
            % (esc(p["url"]), img, esc(host), esc(p["name"]), desc))


# ---------------------------------------------------------------- pages
def build():
    site = load("site.json")
    authors = load("authors.json")
    projects = load("projects.json") if os.path.exists(os.path.join(DATA, "projects.json")) else []
    author_slugs = {a["slug"] for a in authors}
    books = [prepare_book(b, author_slugs) for b in load("books.json")]
    by_slug = {b["slug"]: b for b in books}
    castling_slugs = set(site["castling"])
    show = fetch_podcast()
    global NOW_PLAYING
    if show and show["episodes"]:
        NOW_PLAYING = "Castle of Horror Podcast: " + show["episodes"][0]["title"]

    books_by_author = {}
    for b in books:
        for _, slug, _sep in b["authors"]:
            if slug:
                books_by_author.setdefault(slug, []).append(b)
        # anthology contributors (listed in data/books.json under "contributors")
        for slug in b.get("contributors", []):
            if slug in author_slugs and b not in books_by_author.get(slug, []):
                books_by_author.setdefault(slug, []).append(b)
    def natural(b):  # "Volume 3" before "Volume 10"
        return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", b["title"])]
    for lst in books_by_author.values():
        lst.sort(key=natural)
    author_names = {a["slug"]: a["name"] for a in authors}

    featured = [by_slug[s] for s in site["featured"] if s in by_slug]
    order = site["catalog"] + [s for s in site["castling"] if s not in site["catalog"]]
    order += sorted(s for s in by_slug if s not in order)
    catalog = [by_slug[s] for s in order if s in by_slug]

    # ---- Home
    # Cover collage: leave out the publishers' own titles.
    def by_publishers(x):
        return bool(re.search(r"In Churl Yo|Henderson", x["author"]))
    wall_books = [x for x in featured + [y for y in catalog if y not in featured] if not by_publishers(x)]
    wall_cols = ["", "", ""]
    for i, wb in enumerate(wall_books[:15]):
        # all lazy: on phones the collage is hidden, so its covers are never downloaded there
        wall_cols[i % 3] += '<a href="books/%s/" tabindex="-1"><img src="%s" alt="" width="400" height="600" loading="lazy"></a>' % (
            wb["url_slug"], thumb(wb["cover"], "images/covers"))
    wall = "".join('<div class="wall-col">%s</div>' % c for c in wall_cols)
    total_eps = show["count"] if show else 0
    stats = [("%d" % len(catalog), "books in print"), ("%d" % len(authors), "authors"),
             ("%s" % format(total_eps, ","), "podcast episodes since %s" % (show or {}).get("since", "")),
             ("Daily", "data updates")]
    stats_html = "".join('<li><strong>%s</strong> %s</li>' % (esc(n), esc(l)) for n, l in stats)
    latest = ""
    if show and show["episodes"]:
        e = show["episodes"][0]
        img = e.get("image") or show.get("image")
        art = ('<img class="show-art" src="%s" alt="" width="220" height="220" loading="lazy">' % esc(img)) if img else ""
        latest = f"""
    <div class="on-air">
      {art}
      <div><p class="label">On the air · {esc(show["title"])}</p>{episode_html(e)}</div>
    </div>"""
    rally = ""
    if projects:
        p0 = projects[0]
        img = ('<img src="%s" alt="" width="1200" height="630" loading="lazy">' % esc(p0["image"])) if p0.get("image") else ""
        rally = f"""
    <a class="feature-project" href="{esc(p0["url"])}" target="_blank" rel="noopener">
      {img}
      <div>
        <p class="label">Now live · {esc(re.sub(r"^https?://(www\.)?", "", p0["url"]).rstrip("/"))}</p>
        <h3>{esc(p0["name"])}</h3>
        <p>{esc(p0.get("description", ""))}</p>
        <span class="arrow">Read today's comebacks →</span>
      </div>
    </a>"""
    body = f"""
<section class="hero">
  <div class="wrap hero-grid">
    <div class="hero-copy">
      <p class="label">An independent media company</p>
      <h1>Stories, data and the people who <em>love</em> them.</h1>
      <p class="actions"><a class="button" href="publishing/">Browse the books</a><a class="button ghost" href="podcasts/">Hear the podcast</a></p>
    </div>
    <div class="cover-wall" aria-hidden="true">{wall}</div>
  </div>
</section>
<section class="stats"><ul class="wrap">{stats_html}</ul></section>

<section class="band chapter">
  <div class="wrap">
    <div class="chapter-head">
      <p class="chapter-num">I.</p>
      <div><h2>Publishing</h2><p class="lede">{esc(PILLARS[0][2])}</p></div>
    </div>
    {grid(featured, "", "shelf", eager=5, castling=castling_slugs)}
    <p><a class="text-link" href="publishing/">See all {len(catalog)} books →</a> &nbsp; <a class="text-link" href="submissions/">Send us yours →</a></p>
  </div>
</section>

<section class="band chapter dark battlements">
  <div class="wrap">
    <div class="chapter-head">
      <p class="chapter-num">II.</p>
      <div><h2>Podcasts</h2><p class="lede">{esc(PILLARS[1][2])}</p></div>
    </div>
    {latest}
    <p><a class="text-link" href="podcasts/">All {total_eps:,} episodes →</a></p>
  </div>
</section>

<section class="band chapter pulp">
  <div class="wrap">
    <div class="chapter-head">
      <p class="chapter-num">III.</p>
      <div><h2>Data</h2><p class="lede">{esc(PILLARS[2][2])}</p></div>
    </div>
    {rally}
  </div>
</section>

<section class="band creed">
  <div class="wrap">
    <p class="label">What guides us</p>
    <blockquote>{esc(GUIDES)}</blockquote>
    <a class="text-link" href="about/">More about us →</a>
  </div>
</section>"""
    page("", SITE_NAME, body, 0, "", jsonld=[{"@context": "https://schema.org", "@graph": [
        ORG, {"@type": "WebSite", "@id": SITE_URL + "#site", "url": SITE_URL, "name": SITE_NAME,
              "description": TAGLINE, "publisher": {"@id": SITE_URL + "#org"}}]}])

    # ---- Books (catalog)
    counts = {g: sum(1 for x in catalog if g in x.get("genres", [])) for g in GENRES}
    genre_select = ('<label class="genre-select"><span class="visually-hidden">Genre</span><select id="genre">'
                    '<option value="all">All genres</option>'
                    + "".join('<option value="%s">%s (%d)</option>' % (genre_slug(g), esc(g), counts[g])
                              for g in GENRES if counts[g])
                    + '</select></label>')
    body = page_head("Our books", "Publishing", esc(PILLARS[0][2]), books_subnav("../", "All books")) + f"""
<section class="wrap catalog">
  <div class="toolbar">
    <label class="search"><span class="visually-hidden">Search books</span>
      <input id="q" type="search" placeholder="Search by title or author" autocomplete="off"></label>
    {genre_select}
    <p id="count" class="meta" aria-live="polite">{len(catalog)} books</p>
  </div>
  {grid(catalog, "../", "catalog-grid", eager=8, castling=castling_slugs)}
  <p id="empty" class="empty" hidden>No books match that search.</p>
</section>"""
    page("publishing", "Publishing", body, 1, "Publishing")

    # ---- Castling Books
    castling = [by_slug[s] for s in site["castling"] if s in by_slug]
    body = page_head("Imprint", "Castling Books",
                     "Castling Books is the Castle Bridge Media imprint for juvenile and young adult fiction.",
                     books_subnav("../", "Castling Books")) + f"""
<section class="wrap imprint">
  <img class="imprint-logo" src="../images/castling-logo.png" alt="Castling Books logo" width="509" height="527">
  {grid(castling, "../", eager=6)}
</section>"""
    page("castling-books", "Castling Books", body, 1, "Publishing",
         description="Castling Books is the juvenile and young adult fiction imprint of Castle Bridge Media.")

    # ---- Podcasts
    def ep_item(e):
        img = e.get("image") or (show or {}).get("image")
        thumb = ('<img class="ep-thumb" src="%s" alt="" width="140" height="140" loading="lazy">' % esc(img)) if img else ""
        return '<li class="episode">%s<div>%s</div></li>' % (thumb, episode_html(e))
    eps = "".join(ep_item(e) for e in (show["episodes"] if show else []))
    art = ('<img class="show-art" src="%s" alt="%s artwork" width="240" height="240">'
           % (esc(show["image"]), esc(show["title"]))) if show and show.get("image") else ""
    total = show["count"] if show else 0
    body = page_head("Podcasts", "Podcasts", esc(PILLARS[1][2])) + f"""
<section class="wrap">
  <div class="show" id="show-card">
    {art}
    <div>
      <p class="label">Our show</p>
      <h2>{esc(show["title"]) if show else "Castle of Horror Podcast"}</h2>
      <p>{linkify(esc(show["description"])) if show else ""}</p>
      <p class="actions">
        <a class="button" href="{PODCAST_SHOW_URL}" target="_blank" rel="noopener">Listen on Spreaker</a>
        <a class="button ghost" href="{PODCAST_FEED}" target="_blank" rel="noopener">RSS feed</a>
      </p>
    </div>
  </div>
  <div class="ep-search" id="ep-search">
    <label for="ep-q" class="ep-search-label">Search all {total:,} episodes by movie, show, book, author, director, star or guest</label>
    <input id="ep-q" type="search" placeholder="Try “Hammer”, “John Carpenter” or “Dark Shadows”" autocomplete="off" data-index="episodes.json">
    <p id="ep-status" class="meta" aria-live="polite"></p>
    <ul class="episodes" id="ep-results" hidden></ul>
  </div>
  <div id="ep-latest">
    <div class="section-head"><h2>Latest episodes</h2><span class="meta">{total:,} episodes since {(show or {}).get("since", "")}</span></div>
    <ul class="episodes">{eps}</ul>
  </div>
  <p class="center"><a class="button ghost" href="{PODCAST_SHOW_URL}" target="_blank" rel="noopener">Browse all {total:,} episodes</a></p>
</section>"""
    podcast_ld = {"@context": "https://schema.org", "@type": "PodcastSeries", "name": "Castle of Horror Podcast",
                  "url": SITE_URL + "podcasts/", "webFeed": PODCAST_FEED, "sameAs": [PODCAST_SHOW_URL],
                  "description": (show or {}).get("description") or PILLARS[1][2],
                  "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL}}
    if show and show.get("image"):
        podcast_ld["image"] = show["image"]
    page("podcasts", "Podcasts", body, 1, "Podcasts",
         description="The Castle of Horror Podcast: horror movie panel discussions and author interviews.",
         jsonld=[podcast_ld])

    # ---- Data
    if projects:
        proj = '<ul class="project-grid">%s</ul>' % "".join(project_card(p, "../") for p in projects)
    else:
        proj = '<p class="empty">Our first data sites are on the way.</p>'
    body = page_head("Data", "Data sites", esc(PILLARS[2][2])) + f"""
<section class="wrap">
  <div class="section-head"><h2>Our sites</h2></div>
  {proj}
  <div class="principles">
    <div><h3>Public data</h3><p>Our sites gather publicly available data about what people watch, read, play and talk about.</p></div>
    <div><h3>Sourced stories</h3><p>We turn that data into clear stories and show where every number comes from.</p></div>
    <div><h3>Always current</h3><p>Each site updates itself every day, so what you read reflects what audiences are doing now.</p></div>
  </div>
  <p class="contact-note">Working on something where data could help? <a href="mailto:{EMAIL}">Get in touch</a>.</p>
</section>"""
    page("data", "Data sites", body, 1, "Data", description=PILLARS[2][2][:155])

    # ---- Submissions
    faq = [
        ("It's been six months. Why haven't I heard anything?",
         "<p>We try to respond to every query we receive, but as a small independent publisher, sometimes things unfortunately get pushed. If it's been more than 6 months, feel free to send us a follow-up email.</p><p>If you still do not receive a response, then we have likely passed on your work.</p>"),
        ("Can I mail my query and sample chapters to you?",
         "<p>Castle Bridge Media only accepts electronic submissions at this time.</p>"),
        ("I have a great non-fiction book I'd like to submit. Would you look at it?",
         "<p>Maybe? It depends on the subject matter. Send us a query.</p>"),
        ("Do you give notes or feedback on submissions?",
         "<p>Unfortunately, we usually don't respond with individual feedback on the submissions we receive.</p>"),
        ("Do you accept submissions for the Castle of Horror Anthology series?",
         "<p>The Castle of Horror Anthology series is submission by invitation only at this time.</p>"),
    ]
    faq_html = "".join('<details><summary>%s</summary>%s</details>' % (esc(q), a) for q, a in faq)
    body = page_head("Publishing", "Submissions", "We're always looking for great genre fiction.",
                     books_subnav("../", "Submissions")) + f"""
<section class="wrap two-col">
  <div class="prose">
    <p>Castle Bridge Media is an independent publisher of predominantly genre books, with particular interest in horror, mystery, fantasy, science fiction and thriller. We also dabble in non-fiction titles. Regardless of the genre, if the work is good, we will consider it. Novels should generally run between 80,000 and 120,000 words.</p>
    <p>We will read your query. We generally respond within 3–6 months. If we like your book, we will ask for the completed manuscript. Do not submit a query without a completed manuscript. We also accept simultaneous submissions; just tell us if you've placed your work somewhere else.</p>
    <p>Thank you so much for your interest in Castle Bridge Media!</p>
    <h2>Frequently asked questions</h2>
    <div class="faq">{faq_html}</div>
  </div>
  <aside class="callout">
    <h2>Ready to submit?</h2>
    <p>We take queries through QueryManager.</p>
    <a class="button" href="{QUERY_URL}" target="_blank" rel="noopener">Submit on QueryManager</a>
    <ul class="checklist">
      <li>Completed manuscript</li>
      <li>80,000–120,000 words for novels</li>
      <li>Simultaneous submissions welcome</li>
      <li>Replies in 3–6 months</li>
    </ul>
  </aside>
</section>"""
    page("submissions", "Submissions", body, 1, "Publishing",
         description="How to submit your manuscript to Castle Bridge Media.")

    # ---- Authors
    cards = []
    for a in authors:
        photo = ('<img src="../%s" alt="" loading="lazy" width="240" height="240">' % thumb(a["photo"], "images/authors")) if a["photo"] else ""
        bio = "".join("<p>%s</p>" % esc(p) for p in a["bio"])
        # Optional "links" in authors.json: [{"text": as written in the bio, "url": ...}]. The first place the
        # bio shows that text becomes a link. Placeholders keep one link's text from matching inside another's.
        for i, link in enumerate(a.get("links", [])):
            bio = bio.replace(esc(link["text"]), "\x00%d\x00" % i, 1)
        for i, link in enumerate(a.get("links", [])):
            bio = bio.replace("\x00%d\x00" % i, '<a href="%s" target="_blank" rel="noopener">%s</a>'
                              % (esc(link["url"]), esc(link["text"])))
        titles = books_by_author.get(a["slug"], [])
        tl = ""
        if titles:
            tl = '<p class="author-books">%s</p>' % " · ".join(
                '<a href="../books/%s/">%s</a>' % (b["url_slug"], esc(b["title"])) for b in titles)
        cards.append('<li class="author" id="%s">%s<div><h2>%s</h2>%s<div class="bio">%s</div></div></li>'
                     % (a["slug"], photo, esc(a["name"]), tl, bio))
    letters = []
    for a in authors:
        L = a["name"].replace(".", " ").split()[-1][0].upper()
        if L not in [x[0] for x in letters]:
            letters.append((L, a["slug"]))
    index = "".join('<a href="#%s">%s</a>' % (slug, L) for L, slug in letters)
    body = page_head("Publishing", "Authors", "The writers, editors and artists who publish with us.",
                     books_subnav("../", "Authors")) + f"""
<section class="wrap">
  <nav class="alpha" aria-label="Authors by surname">{index}</nav>
  <ul class="author-grid">{"".join(cards)}</ul>
</section>"""
    page("authors", "Authors", body, 1, "Publishing", description="The authors of Castle Bridge Media.")

    # ---- About
    # "In the press": items with "featured": true in site.json show first; the rest sit behind a "Show all"
    # toggle. Both keep the list's order (newest first).
    def press_items(items):
        return "".join(
            '<li><a href="%s" target="_blank" rel="noopener">%s</a>%s</li>'
            % (esc(p["href"]), esc(p["title"]), ' <span class="meta">%s</span>' % esc(p["source"]) if p["source"] else "")
            for p in items)
    top = [p for p in site["press"] if p.get("featured")]
    rest = [p for p in site["press"] if not p.get("featured")]
    press = '<ul class="press">%s</ul>' % press_items(top or rest)
    if top and rest:
        press += ('<details class="press-more"><summary><span class="if-closed">Show all %d</span><span class="if-open">Show fewer</span></summary><ul class="press">%s</ul></details>'
                  % (len(site["press"]), press_items(rest)))
    what = "".join('<div><h3>%s</h3><p>%s</p></div>' % (esc(t), esc(d)) for t, _, d, _ in PILLARS)
    # Leadership (data/site.json "leadership"); *Title* in a bio becomes an italic title.
    def leader_card(p):
        paras = ["<p>%s</p>" % re.sub(r"\*(.+?)\*", r"<cite>\1</cite>", esc(x)) for x in p["bio"]]
        # The first paragraph always shows; the rest opens with the "+ Full bio" toggle.
        bio = paras[0] + ('<details class="leader-more"><summary>Full bio</summary>%s</details>' % "".join(paras[1:])
                          if len(paras) > 1 else "")
        photo = ('<img src="../%s" alt="" loading="lazy" width="240" height="288">' % thumb(p["photo"], "images/authors")
                 if p.get("photo") else "")
        return ('<li class="leader">%s<div><h3>%s</h3><p class="leader-role">%s</p><div class="leader-bio">%s</div></div></li>'
                % (photo, esc(p["name"]), esc(p.get("role", "")), bio))
    leaders = ('<section class="leadership" id="leadership"><div class="section-head"><h2>Leadership</h2></div>'
               '<ul class="leaders">%s</ul></section>' % "".join(leader_card(p) for p in site.get("leadership", []))
               if site.get("leadership") else "")
    body = page_head("About", "About Castle Bridge Media", esc(TAGLINE)) + f"""
<section class="wrap">
  <div class="principles">{what}</div>
  <div class="guides">
    <p class="label">What guides us</p>
    <blockquote>{esc(GUIDES)}</blockquote>
  </div>
  {leaders}
  <section class="press-section" id="press">
    <div class="section-head"><h2>In the press</h2><span class="meta">{len(site["press"])} articles, reviews and interviews</span></div>
    {press}
  </section>
  <section class="contact" id="contact">
    <h2>Contact us</h2>
    <p class="contact-intro">Questions, submissions, partnerships or press: send us a message and we'll get back to you.</p>
    <form class="contact-card" id="contact-form" method="POST" target="contact-sink"
          action="https://docs.google.com/forms/d/e/{CONTACT_FORM_ID}/formResponse">
      <div class="field-row">
        <label class="field"><span>Name</span><input name="{CONTACT_FIELDS["name"]}" type="text" autocomplete="name" required></label>
        <label class="field"><span>Email</span><input name="{CONTACT_FIELDS["email"]}" type="email" autocomplete="email" required></label>
      </div>
      <label class="field"><span>Subject</span><input name="{CONTACT_FIELDS["subject"]}" type="text" required></label>
      <label class="field"><span>Message</span><textarea name="{CONTACT_FIELDS["message"]}" rows="6" required></textarea></label>
      <input type="hidden" name="emailAddress" value="">
      <div class="form-actions">
        <button class="button" type="submit">Send message</button>
        <p class="meta">Prefer email? <a href="mailto:{EMAIL}">{EMAIL}</a></p>
      </div>
      <p class="form-status" role="status" aria-live="polite"></p>
    </form>
    <div class="contact-card contact-thanks" id="contact-thanks" hidden tabindex="-1">
      <h3>Thanks, your message is on its way.</h3>
      <p>We read everything and will reply as soon as we can.</p>
      <button class="button ghost" type="button" id="contact-again">Send another message</button>
    </div>
    <iframe name="contact-sink" title="Form submission" hidden></iframe>
  </section>
</section>"""
    page("about", "About", body, 1, "About")

    # ---- Product pages
    related_pool = featured + [b for b in catalog if b not in featured]
    for b in books:
        up = "../../"
        names = []
        for name, slug, sep in b["authors"]:
            names.append('<a href="%sauthors/#%s">%s</a>' % (up, slug, esc(name)) if slug else esc(name))
        byline = '<p class="byline">by %s</p>' % "".join(names) if b["author"] else ""
        badge = '<span class="badge static">%s</span>' % esc(badge_text(b)) if badge_text(b) else ""
        label = "Pre-order on Amazon" if "pre" in b["ribbon"].lower() else "Buy on Amazon"
        buttons = ""
        # Amazon is the main (red) button; Bookshop.org follows in white when the book has a print ISBN.
        if b["buy"]:
            buttons += '<a class="button" href="%s" target="_blank" rel="noopener">%s</a>' % (esc(b["buy"]), label)
        isbn = re.sub(r"[^0-9X]", "", (b.get("isbn") or "").upper())
        bookshop = "https://bookshop.org/a/%s/%s" % (BOOKSHOP_AFFILIATE_ID, isbn) if len(isbn) == 13 else ""
        if bookshop:
            buttons += ('<a class="button ghost" href="%s" target="_blank" rel="noopener sponsored">%s on Bookshop.org</a>'
                        % (esc(bookshop), "Pre-order" if "pre" in b["ribbon"].lower() else "Buy"))
        if b["sample"]:
            # On phones Amazon's web sample reader is unreliable, so site.js sends phones to the book's
            # Amazon page instead, where Amazon's own "Read sample" button works in the app and mobile site.
            buttons += ('<a class="button ghost sample-link" href="%s" data-mobile-href="%s" target="_blank" rel="noopener">Read a sample</a>'
                        % (esc(b["sample"]), esc(b["buy"] or b["sample"])))
        note = '<p class="note">%s</p>' % esc(b["note"]) if b["note"] else ""
        disclosure = ('<p class="affiliate-note">Bookshop.org supports independent bookstores. We earn a small '
                      'commission when you buy through our Bookshop.org link. <a href="%sprivacy/#affiliate">More</a></p>'
                      % up) if bookshop else ""
        imprint = ('<p class="meta">A <a href="%scastling-books/">Castling Books</a> title for young readers</p>' % up
                   if b["slug"] in castling_slugs else "")
        def by_last_name(c):  # "Katya de Becerra" -> Becerra, "P. J. (Tricia) Hoover" -> Hoover
            parts = author_names[c].replace(".", " ").split()
            return (parts[-1].lower(), author_names[c].lower())
        names_c = [('<a href="%sauthors/#%s">%s</a>' % (up, c, esc(author_names[c])))
                   for c in sorted((c for c in b.get("contributors", []) if c in author_names), key=by_last_name)]
        contributors = ('<p class="contributors"><span>Stories by</span> %s</p>' % ", ".join(names_c)) if names_c else ""
        tags = "".join('<a class="tag" href="%spublishing/#%s">%s</a>' % (up, genre_slug(g), esc(g))
                       for g in b.get("genres", []))
        tags = '<p class="tags">%s</p>' % tags if tags else ""
        # related titles: ones sharing the most genres first
        g0 = set(b.get("genres", []))
        ranked = sorted(related_pool, key=lambda r: -len(g0 & set(r.get("genres", []))))
        related = [r for r in ranked if r["slug"] != b["slug"]][:5]
        body = f"""
<article class="wrap product">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="{up}publishing/">Books</a> <span aria-hidden="true">/</span> {esc(b["title"])}</nav>
  <div class="product-grid">
    <div class="product-cover"><img src="{up}{b["cover"]}" alt="Cover of {esc(b["title"])}" width="400" height="600"></div>
    <div class="product-info">
      {badge}
      <h1>{esc(b["title"])}</h1>
      {byline}
      {imprint}
      {contributors}
      {tags}
      {note}
      <div class="actions">{buttons}</div>
      <div class="prose">{b["body"]}</div>
      {disclosure}
    </div>
  </div>
</article>
<section class="band band-alt">
  <div class="wrap">
    <div class="section-head"><h2>More from Castle Bridge Media</h2><a class="text-link" href="{up}publishing/">All books →</a></div>
    {grid(related, up, "shelf")}
  </div>
</section>"""
        plain_desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(b["body"]))).strip()
        book_url = SITE_URL + "books/%s/" % b["url_slug"]
        people = [{"@type": "Person", "name": n, **({"url": SITE_URL + "authors/#" + sl} if sl else {})}
                  for n, sl, sep in b["authors"] if not sep]
        contributors_ld = [{"@type": "Person", "name": author_names[c], "url": SITE_URL + "authors/#" + c}
                           for c in b.get("contributors", []) if c in author_names]
        book_ld = {"@type": "Book", "@id": book_url + "#book", "name": b["title"], "url": book_url,
                   "image": SITE_URL + b["cover"], "description": trim_description(plain_desc, 500),
                   "genre": b.get("genres", []), "inLanguage": "en", "publisher": {"@id": SITE_URL + "#org"}}
        if people:
            book_ld["author"] = people
        if contributors_ld:
            book_ld["contributor"] = contributors_ld
        if b["buy"]:
            book_ld["sameAs"] = [b["buy"]]
        if len(isbn) == 13:
            book_ld["isbn"] = isbn
        crumbs = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Publishing", "item": SITE_URL + "publishing/"},
            {"@type": "ListItem", "position": 2, "name": b["title"], "item": book_url}]}
        page("books/" + b["url_slug"], b["name"], body, 2, "Publishing",
             description=plain_desc, og_image=b["cover"], og_type="book",
             jsonld=[{"@context": "https://schema.org", "@graph": [book_ld, crumbs, ORG]}])

    # ---- Privacy policy
    body = page_head("About", "Privacy policy", "Last updated %s" % PRIVACY_UPDATED) + f"""
<section class="wrap">
  <div class="prose privacy">
    <p>Castle Bridge Media (“we,” “us”) runs castlebridgemedia.com. This page explains what information the site
    collects, how it is used, and the choices you have. In short: we don’t sell your information, we don’t run
    advertising trackers, and the site itself sets no cookies.</p>

    <h2>Information you give us</h2>
    <p>If you use the contact form on our <a href="../about/#contact">About page</a>, we receive your name, email address,
    subject and message. The form is processed by Google Forms, and responses are stored in our Google account. If you
    email us, we receive your message and email address. We use this information only to reply to you and to handle
    your request, such as a submission, partnership or press inquiry. We keep it as long as needed for that purpose and
    delete it on request.</p>
    <p>Manuscript queries are made through QueryManager, which has its own privacy policy.</p>

    <h2>Information collected automatically</h2>
    <p>Like every website, ours is delivered by servers that see basic technical details of each visit, such as your
    IP address, browser type and the page requested.</p>
    <ul>
      <li><strong>Hosting.</strong> The site is hosted by Cloudflare, which processes these details to deliver pages and
      protect the site from abuse.</li>
      <li><strong>Visitor statistics.</strong> We use Cloudflare Web Analytics to see how many people visit and which
      pages they read. It doesn’t use cookies, doesn’t follow you across other sites and doesn’t identify you; it
      records things like the page viewed, the referring site, your browser and device type, and your country.</li>
      <li><strong>Fonts.</strong> Our typefaces load from Google Fonts, so your browser contacts Google’s servers.</li>
      <li><strong>Podcast audio.</strong> Episodes on our <a href="../podcasts/">Podcasts page</a> stream from Spreaker,
      our podcast host, through Podtrac, an industry service that counts downloads. Episode artwork also loads from
      Spreaker. When you press play, these services receive your IP address and device details.</li>
    </ul>
    <p>We don’t use advertising or cross-site tracking scripts, and we don’t combine this information to identify
    you.</p>

    <h2 id="affiliate">Bookshop.org affiliate links</h2>
    <p>Castle Bridge Media is an affiliate of Bookshop.org, which supports independent bookstores. When you buy a book
    through one of our Bookshop.org links, we earn a small commission at no extra cost to you. Bookshop.org may use
    cookies on its own site to credit the sale to us; we don’t receive your personal or payment information.</p>

    <h2>Links to other sites</h2>
    <p>Our pages link to other sites, including Amazon, Bookshop.org, Spreaker, Instagram and Threads. When you follow
    a link, that site’s own privacy policy applies.</p>

    <h2>Children</h2>
    <p>Some of our books are for young readers, but this site is meant for adults. We don’t knowingly collect personal
    information from children under 13. If you believe a child has sent us information, contact us and we will
    delete it.</p>

    <h2>Your choices and rights</h2>
    <p>You can ask us what personal information we hold about you, or ask us to correct or delete it, by emailing
    <a href="mailto:{EMAIL}">{EMAIL}</a>. Depending on where you live, you may have further rights under laws
    such as the GDPR or California privacy law; we will honor them.</p>

    <h2>Changes to this policy</h2>
    <p>If we change this policy, we will update it here and change the date at the top.</p>

    <h2>Contact</h2>
    <p>Castle Bridge Media, {LOCATION} · <a href="mailto:{EMAIL}">{EMAIL}</a></p>
  </div>
</section>"""
    page("privacy", "Privacy policy", body, 1, "About",
         description="How the Castle Bridge Media website handles your information, and our Bookshop.org affiliate disclosure.")

    # ---- 404 page (GitHub Pages / Netlify serve /404.html)
    body = page_head("404", "Page not found", "Sorry, we couldn't find that page.") + """
<section class="wrap"><p class="actions"><a class="button" href="/">Go to the home page</a><a class="button ghost" href="/publishing/">Browse books</a></p></section>"""
    page("", "Page not found", body, None, filename="404.html", noindex=True)

    # ---- sitemap, robots.txt and Cloudflare headers
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u in sorted(set(SITEMAP), key=lambda u: (u.count("/"), u)):
            f.write("  <url><loc>%s</loc></url>\n" % esc(u))
        f.write("</urlset>\n")
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % SITE_URL)
    with open(os.path.join(ROOT, "_redirects"), "w", encoding="utf-8") as f:
        f.write("# Cloudflare Pages redirects (generated by build.py)\n"
                "# The podcast page was /podcast-1/ on the old Wix site.\n"
                "/podcast-1 /podcasts/ 301\n"
                "/podcast-1/* /podcasts/:splat 301\n"
                "# Internal notes are kept in the repo but not served on the site.\n"
                "/HANDOFF.md / 302\n"
                "/CLAUDE.md / 302\n"
                "/catalog /publishing/ 301\n"
                "/catalog/ /publishing/ 301\n")
        for b in books:  # old Wix book pages: /product-page/<wix-slug>
            for tail in ("", "/"):
                f.write("/product-page/%s%s /books/%s/ 301\n" % (b["slug"], tail, b["url_slug"]))
    with open(os.path.join(ROOT, "_headers"), "w", encoding="utf-8") as f:
        f.write("""# Cloudflare Pages headers (generated by build.py)
# Keep Cloudflare's own addresses out of search results; the real site is castlebridgemedia.com.
https://castlebridgemedia.pages.dev/*
  X-Robots-Tag: noindex
https://:version.castlebridgemedia.pages.dev/*
  X-Robots-Tag: noindex

/images/*
  Cache-Control: public, max-age=604800
/css/*
  Cache-Control: public, max-age=31536000, immutable
/js/*
  Cache-Control: public, max-age=31536000, immutable
""")

    print("Built %d books, %d authors, %d press links, %d data projects." % (len(books), len(authors), len(site["press"]), len(projects)))


if __name__ == "__main__":
    build()
