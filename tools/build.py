#!/usr/bin/env python3
"""Builds the Favalia website from src/ into this folder. Python 3 standard library only.

    python3 tools/build.py

The site is in three languages. English lives at the root (/, /word-duel/ ...), French under /fr/ and
Spanish under /es/, with the same folder layout in each.

src/site.json            studio details and one entry per game. When a game goes live, put its
                         App Store number in "appStoreId" and rebuild: every "Coming soon" for it
                         turns into the App Store badge (in each language).
src/i18n.json            the words used by the shared header, footer, menu and buttons, per language.
src/partials/            head, header and footer shared by every page, and icons/*.svg
src/pages/<lang>/*.html  one file per page and language (en, fr, es). The first line is an HTML
                         comment holding the page's settings as JSON ("out", "title", "description",
                         ...). A page should exist in all three languages under the same "out".

Placeholders: {{root}} relative path to the site root (assets), {{l}} relative path to the current
language's home (page links), {{t:key}} a word from i18n.json, {{lang}}, {{svg:name}}, {{cta:game}},
{{appurl:game}}, {{status:game}}, {{game:game:key}}, {{site:key}}, {{page:key}}, {{cur:nav}},
{{alt:lang}} this page in another language, {{v:path}} (cache key).
{{section}} games, education or studio; {{home}} and {{hub:section}} the front page of a section.
Blocks: <!--in:games,studio--> ...only on pages of these sections... <!--/in-->
        <!--live:game--> ...shown once the game has an App Store ID... <!--else--> ...until then... <!--/live-->

Sections: games and education each have their own menu, footer and front page. The front pages are
/games/ and /educational/ here, and the whole of games.favalia.ca and educational.favalia.ca, which the
build writes to sites/<address>/ (not part of this repository, each folder has its own). When an address
works, set "live": true for it in src/site.json: every link to the front page then uses the address.
"""
import hashlib
import html
import json
import pathlib
import posixpath
import re
import sys

SITE_DIR = pathlib.Path(__file__).resolve().parent.parent
SRC = SITE_DIR / "src"
if not (SITE_DIR / ".favalia-website").exists():
    sys.exit("This script only writes into the favalia.ca website folder.")

LANGS = ["en", "fr", "es"]
OG_LOCALE = {"en": "en_CA", "fr": "fr_CA", "es": "es_ES"}
BADGE_LANG = {"en": "en-us", "fr": "fr-ca", "es": "es-mx"}

site = json.loads((SRC / "site.json").read_text())
i18n = json.loads((SRC / "i18n.json").read_text())
games = site["games"]
sections = site["sections"]
partials = {p.stem: p.read_text() for p in (SRC / "partials").glob("*.html")}
icons = {p.stem: p.read_text().strip() for p in (SRC / "partials" / "icons").glob("*.svg")}
BADGE = "https://toolbox.marketingtools.apple.com/api/v2/badges/download-on-the-app-store/black/"
TOKEN = re.compile(r"\{\{([a-zA-Z]+)(?::([^}]*))?\}\}")
IN = re.compile(r"<!--in:([a-z,]+)-->(.*?)<!--/in-->", re.S)
LIVE = re.compile(r"<!--live:([a-z-]+)-->(.*?)<!--else-->(.*?)<!--/live-->", re.S)
warnings = []


def t(lang, key):
    if key in i18n[lang]:
        return i18n[lang][key]
    warnings.append(f"missing translation {lang}:{key}")
    return i18n["en"].get(key, key)


def app_url(slug):
    g = games[slug]
    return f"https://apps.apple.com/app/{g['appStoreSlug']}/id{g['appStoreId']}" if g.get("appStoreId") else ""


def localized(value, lang):
    return value.get(lang, value["en"]) if isinstance(value, dict) else value


def cta(slug, lang):
    g = games[slug]
    if app_url(slug):
        label = t(lang, "badge.aria").replace("{name}", g["name"])
        return (f'<a class="appstore" href="{app_url(slug)}" data-game="{slug}" aria-label="{label}">'
                f'<img src="{BADGE}{BADGE_LANG[lang]}" alt="{t(lang, "badge.alt")}" height="54" loading="lazy"></a>')
    return f'<span class="soon">{t(lang, "cta.soon")}</span>'


def version(rel):
    return hashlib.md5((SITE_DIR / rel).read_bytes()).hexdigest()[:8]


def folder(out):
    """The URL folder of an output file: 'fr/word-duel/index.html' -> 'fr/word-duel'."""
    return posixpath.dirname(out) or "."


def rel_url(from_out, to_out):
    r = posixpath.relpath(folder(to_out), folder(from_out))
    return "./" if r == "." else r + "/"


def abs_url(out):
    return f'{site["domain"]}/{out.removesuffix("index.html")}'


def section_of(rel):
    """Games and their help pages are "games", learning apps "education", everything else "studio"."""
    first = rel.split("/")[0]
    if first in games:
        return games[first].get("section", "games")
    return next((k for k, v in sections.items() if rel == v["path"] + "index.html"), "games" if first == "support" else "studio")


def hub_url(section, lang):
    """The public address of a section's front page."""
    folder_ = "" if lang == "en" else lang + "/"
    sec = sections[section]
    return f'https://{sec["host"]}/{folder_}' if sec["live"] else f'{site["domain"]}/{folder_}{sec["path"]}'


def plain(fragment):
    """The words of a piece of rendered HTML, on one line."""
    fragment = re.sub(r"</(p|li|h\d)>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def app_graph(page, org, words):
    """Structured data for a page about a learning app ("jsonld": "app:<slug>"). The questions, the video's
    chapters and its words are read from the visible page, so the two can never say different things."""
    slug = page["jsonld"].split(":", 1)[1]
    g, lang, url, domain = games[slug], page["lang"], page["url"], site["domain"]
    body = words(page["body"])
    offers = []
    for o in g["offers"]:
        offer = {"@type": "Offer", "name": localized(o["name"], lang), "price": o["price"], "priceCurrency": "USD"}
        if o.get("period"):
            offer["priceSpecification"] = {"@type": "UnitPriceSpecification", "price": o["price"], "priceCurrency": "USD", "billingDuration": o["period"]}
        offers.append(offer)
    app = {
        "@type": "MobileApplication", "@id": url + "#app", "name": g["name"],
        "alternateName": f'{g["name"]}: {localized(g["subtitle"], lang)}',
        "description": page["description"], "url": url, "inLanguage": g["languages"],
        "image": f"{domain}/assets/img/{slug}/icon.png",
        "screenshot": [f"{domain}/assets/img/{slug}/{s}" for s in page.get("screenshots", [])],
        "operatingSystem": g["os"], "applicationCategory": g["category"],
        "applicationSubCategory": localized(g["genre"], lang), "contentRating": g["age"],
        "typicalAgeRange": g["ages"], "audience": {"@type": "PeopleAudience", "suggestedMinAge": int(g["ages"].split("-")[0]), "suggestedMaxAge": int(g["ages"].split("-")[1])},
        "teaches": page.get("teaches", []), "featureList": page.get("features", []),
        "isAccessibleForFree": False, "offers": offers,
        "author": {"@id": domain + "/#org"}, "publisher": {"@id": domain + "/#org"},
    }
    if app_url(slug):
        app["installUrl"] = app["downloadUrl"] = app_url(slug)
    graph = [
        {"@type": "WebPage", "@id": url + "#page", "url": url, "name": page["title"], "description": page["description"], "inLanguage": lang,
         "datePublished": page["published"], "dateModified": page["updated"], "about": {"@id": url + "#app"}, "publisher": {"@id": domain + "/#org"}},
        app,
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": site["studio"], "item": abs_url("index.html" if lang == "en" else lang + "/index.html")},
            {"@type": "ListItem", "position": 2, "name": t(lang, "sec." + page["section"]), "item": hub_url(page["section"], lang)},
            {"@type": "ListItem", "position": 3, "name": g["name"], "item": url}]},
        {**org, "@id": domain + "/#org"},
    ]
    v = page.get("video")
    if v:
        clips = [(int(m[1]), plain(m[2])) for m in re.finditer(r'<a[^>]*data-seek="(\d+)"[^>]*>.*?<b>(.*?)</b>', body, re.S)]
        said = re.search(r"<div[^>]*data-transcript[^>]*>(.*?)</div>", body, re.S)
        graph.append({
            "@type": "VideoObject", "@id": url + "#video", "name": v["name"], "description": v["description"], "inLanguage": v["lang"],
            "thumbnailUrl": f'{domain}/assets/video/{v["file"]}.webp', "contentUrl": f'{domain}/assets/video/{v["file"]}.mp4',
            "uploadDate": page["published"] + "T12:00:00-05:00", "duration": f'PT{v["seconds"] // 60}M{v["seconds"] % 60}S',
            "transcript": re.sub(r"\b\d+:\d\d ", "", plain(said[1])) if said else None,
            "hasPart": [{"@type": "Clip", "name": n, "startOffset": s, "endOffset": clips[i + 1][0] if i + 1 < len(clips) else v["seconds"], "url": f"{url}?t={s}"}
                        for i, (s, n) in enumerate(clips)]})
    asked = re.findall(r"<summary>(.*?)</summary>\s*<div class=\"answer\">(.*?)</div>", body, re.S)
    if asked:
        graph.append({"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
            {"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in asked]})
    return {"@context": "https://schema.org", "@graph": graph}


def json_ld(page, words):
    kind = page.get("jsonld")
    if not kind:
        return ""
    org = {"@type": "Organization", "name": site["studio"], "url": site["domain"] + "/",
           "logo": site["domain"] + "/apple-touch-icon.png", "email": site["email"],
           "address": {"@type": "PostalAddress", "addressLocality": site["city"],
                       "addressRegion": site["region"], "addressCountry": "CA"}}
    if kind == "org":
        data = {"@context": "https://schema.org", "@graph": [{**org, "@id": site["domain"] + "/#org"}, {
            "@type": "WebSite", "@id": site["domain"] + "/#site", "name": site["studio"], "url": site["domain"] + "/",
            "inLanguage": LANGS, "publisher": {"@id": site["domain"] + "/#org"}}]}
    elif kind.startswith("hub:"):
        lang, folder_ = page["lang"], "" if page["lang"] == "en" else page["lang"] + "/"
        apps = [s for s, g in games.items() if g.get("section", "games") == kind[4:]]
        data = {"@context": "https://schema.org", "@graph": [{
            "@type": "CollectionPage", "@id": page["url"] + "#page", "url": page["url"], "name": page["title"],
            "description": page["description"], "inLanguage": lang, "publisher": {"@id": site["domain"] + "/#org"},
            "mainEntity": {"@type": "ItemList", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": games[s]["name"], "url": f'{site["domain"]}/{folder_}{s}/'}
                for i, s in enumerate(apps)]}}, {**org, "@id": site["domain"] + "/#org"}]}
    elif kind.startswith("app:"):
        data = app_graph(page, org, words)
    else:
        slug = kind.split(":", 1)[1]
        g = games[slug]
        data = {
            "@context": "https://schema.org",
            "@type": "MobileApplication",
            "name": g["name"],
            "alternateName": f'{g["name"]}: {localized(g["subtitle"], page["lang"])}',
            "description": page["description"],
            "url": page["url"],
            "inLanguage": page["lang"],
            "image": f'{site["domain"]}/assets/img/{slug}/icon.png',
            "operatingSystem": "iOS, iPadOS",
            "applicationCategory": "GameApplication",
            "applicationSubCategory": localized(g["genre"], page["lang"]),
            "contentRating": g["age"],
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "author": org,
            "publisher": org,
        }
        if app_url(slug):
            data["installUrl"] = app_url(slug)
            data["downloadUrl"] = app_url(slug)
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def render(text, page, siblings):
    lang, root, out = page["lang"], page["root"], page["out"]
    home = root if lang == "en" else root + lang + "/"
    single = page.get("single") or len(siblings) < 2

    def alt(other):
        if single or other not in siblings:
            return root if other == "en" else root + other + "/"
        target = siblings[other]["out"]
        return "/" + target.removesuffix("index.html") if root.startswith("/") else rel_url(out, target)

    def sub(m):
        key, arg = m.group(1), m.group(2)
        if key == "root":
            return root
        if key == "l":
            return home
        if key == "section":
            return page["section"]
        if key == "hub":
            if arg == page.get("hosted"):
                return rel_url(out, "index.html" if lang == "en" else lang + "/index.html")
            return hub_url(arg, lang) if sections[arg]["live"] else home + sections[arg]["path"]
        if key == "home":
            return home if page["section"] == "studio" else "{{hub:" + page["section"] + "}}"
        if key == "secname":
            return t(lang, "sec." + page["section"])
        if key == "homename":
            return t(lang, "nav.home" if page["section"] == "studio" else "home." + page["section"])
        if key == "manifest":
            return "" if page.get("hosted") else f'<link rel="manifest" href="{root}site.webmanifest">'
        if key == "lang":
            return lang
        if key == "t":
            return t(lang, arg)
        if key == "svg":
            return icons[arg]
        if key == "cta":
            return cta(arg, lang)
        if key == "appurl":
            return app_url(arg) or (home + arg + "/")
        if key == "status":
            return t(lang, "status.live" if app_url(arg) else "status.soon")
        if key == "game":
            slug, field = arg.split(":")
            value = localized(games[slug][field], lang)
            if field in ("support", "privacy", "terms") and not re.match(r"^[a-z]+:", value):
                return home + value
            return value
        if key == "site":
            return str(site[arg])
        if key == "page":
            value = page.get(arg, "")
            if arg == "bodyClass":
                return " " + value if value else ""
            return value if arg == "extraHead" else html.escape(value, quote=True)
        if key == "cur":
            return ' aria-current="page"' if page.get("nav") == arg else ""
        if key == "curlang":
            return ' aria-current="true"' if arg == lang else ""
        if key == "alt":
            return alt(arg)
        if key == "locale":
            return OG_LOCALE[lang]
        if key == "hreflang":
            if single:
                return ""
            links = [f'<link rel="alternate" hreflang="{l}" href="{siblings[l]["url"]}">' for l in LANGS if l in siblings]
            links.append(f'<link rel="alternate" hreflang="x-default" href="{siblings["en"]["url"]}">')
            locales = "".join(f'\n<meta property="og:locale:alternate" content="{OG_LOCALE[l]}">' for l in LANGS if l != lang and l in siblings)
            return "\n".join(links) + locales
        if key == "langredirect":
            # First visit to an English page with a French or Spanish browser: show that language once.
            # A choice made in the language switch is remembered and always wins.
            if single or lang != "en":
                return ""
            targets = ",".join(f"{l}:'{alt(l)}'" for l in LANGS if l != "en" and l in siblings)
            return ("<script>(function(){var A={" + targets + "},p=favaliaStore.get('favalia-lang');"
                    "if(p||/^https?:\\/\\/([a-z]+\\.)?favalia\\.ca\\//.test(document.referrer)||document.referrer.indexOf(location.host)>-1)return;var n=navigator.languages||[navigator.language||''];"
                    "for(var i=0;i<n.length;i++){var c=String(n[i]).slice(0,2).toLowerCase();if(c==='en')return;"
                    "if(A[c]){location.replace(A[c]+location.hash);return}}})();</script>")
        if key == "v":
            return version(arg)
        if key == "partial":
            return partials[arg]
        if key == "jsonld":
            return json_ld(page, lambda text: render(text, page, siblings))
        if key == "scripts":
            return "\n".join(
                f'<script src="{root}assets/js/{s}?v={version("assets/js/" + s)}" defer></script>'
                for s in page.get("scripts", []))
        raise KeyError(f"Unknown placeholder {m.group(0)} in {out}")

    text = LIVE.sub(lambda m: m.group(2) if app_url(m.group(1)) else m.group(3), text)
    for _ in range(6):
        # Shared pieces arrive with the first round, so their section blocks are settled here.
        new = TOKEN.sub(sub, IN.sub(lambda m: m.group(2) if page["section"] in m.group(1).split(",") else "", text))
        if new == text:
            break
        text = new
    return text


def llms_txt(pages):
    """/llms.txt: a plain summary of the site for AI assistants that look for one (https://llmstxt.org).
    Google Search does not use it, and nothing here is missing from the pages themselves."""
    def row(p):
        return f'- [{p["title"].split(" · ")[0]}]({p["url"]}): {p["description"]}'
    en = [p for p in pages if p["lang"] == "en"]
    apps = [p for p in en if str(p.get("jsonld", "")).startswith(("game:", "app:"))]
    hubs = [p for p in en if p.get("hub")]
    help_ = [p for p in en if p not in apps + hubs and p["out"] != "index.html"]
    home = next(p for p in en if p["out"] == "index.html")
    out = [f'# {site["studio"]}', "", f'> {home["description"]}', "",
           f'{site["studio"]} is an independent studio in {site["city"]}, {site["region"]}, Canada. Contact: {site["email"]}.']
    for h in hubs:
        out += ["", f'## {t("en", "sec." + h["section"])}', "", row(h)] + [row(p) for p in apps if p["section"] == h["section"]]
    for p in apps:
        if p.get("facts"):
            out += ["", f'## About {games[p["jsonld"].split(":", 1)[1]]["name"]}', ""] + [f"- {f}" for f in p["facts"]]
    out += ["", "## Help and privacy", ""] + [row(p) for p in help_]
    out += ["", "## Optional", ""] + [row(p) for p in pages if p["lang"] != "en" and p["rel"] in {a["rel"] for a in apps}]
    (SITE_DIR / "llms.txt").write_text("\n".join(out) + "\n")
    print("  llms.txt")


REDIRECT = """<!doctype html>
<html lang="{lang}">
<meta charset="utf-8">
<title>{title}</title>
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0; url={url}">
<script>location.replace("{url}" + location.search + location.hash)</script>
<p><a href="{url}">{title}</a></p>
</html>
"""


def write_site(section, pages, by_rel):
    """games.favalia.ca or educational.favalia.ca: the section's front page in each language. Pictures, styles and
    every other page stay on favalia.ca; the same path here leads to the page there."""
    sec, base = sections[section], site["domain"] + "/"
    folder_ = SITE_DIR / "sites" / sec["host"]
    files = {"CNAME": sec["host"] + "\n", ".nojekyll": ""}
    group = by_rel[sec["path"] + "index.html"]
    hosted = {l: {**p, "root": base, "hosted": section, "out": "index.html" if l == "en" else l + "/index.html"} for l, p in group.items()}
    for p in hosted.values():
        files[p["out"]] = render("{{partial:head}}{{partial:header}}" + p["body"].strip("\n") + "\n{{partial:footer}}", p, hosted)
    for p in pages:
        if p["section"] == section and not p.get("hub"):
            files[p["out"]] = REDIRECT.format(lang=p["lang"], url=p["url"], title=html.escape(p["title"]))
    files["404.html"] = ('<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n<meta name="robots" content="noindex">\n<title>Favalia</title>\n'
                         f'<script>location.replace("{site["domain"]}" + location.pathname + location.search + location.hash)</script>\n'
                         f'<p><a href="{base}">favalia.ca</a></p>\n</html>\n')
    files["robots.txt"] = f'User-agent: *\nAllow: /\n\nSitemap: https://{sec["host"]}/sitemap.xml\n'
    files["sitemap.xml"] = sitemap([group])
    for name, text in files.items():
        (folder_ / name).parent.mkdir(parents=True, exist_ok=True)
        (folder_ / name).write_text(text)
    print(f'  sites/{sec["host"]}/ ({len(files)} files)')


def sitemap(groups):
    rows = []
    for group in groups:
        for lang, p in group.items():
            alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{l}" href="{group[l]["url"]}"/>'
                           for l in LANGS if l in group and len(group) > 1)
            rows.append(f'  <url><loc>{p["url"]}</loc>{alts}\n  </url>\n')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
            + "".join(rows) + "</urlset>\n")


def build():
    pages = []
    for lang in LANGS:
        for src in sorted((SRC / "pages" / lang).glob("*.html")):
            raw = src.read_text()
            head, _, body = raw.partition("-->")
            page = json.loads(head.strip().removeprefix("<!--"))
            page["lang"] = lang
            page["rel"] = page["out"]
            page["out"] = page["out"] if lang == "en" else f'{lang}/{page["out"]}'
            page["body"] = body
            page["section"] = section_of(page["rel"])
            page["hub"] = page["section"] != "studio" and page["rel"] == sections[page["section"]]["path"] + "index.html"
            if page["hub"]:
                page["url"] = hub_url(page["section"], lang)
            page.setdefault("root", "../" * page["out"].count("/"))
            page.setdefault("url", abs_url(page["out"]))
            page.setdefault("ogTitle", page["title"])
            og = page.get("og", "favalia")
            page["og"] = og if lang == "en" else f"{og}-{lang}"
            if not (SITE_DIR / f'assets/img/og/{page["og"]}.jpg').exists():
                warnings.append(f'missing share image assets/img/og/{page["og"]}.jpg ({page["out"]})')
            page.setdefault("bodyClass", "")
            pages.append(page)

    by_rel = {}
    for p in pages:
        by_rel.setdefault(p["rel"], {})[p["lang"]] = p
    for rel, group in by_rel.items():
        if not any(p.get("single") for p in group.values()):
            for lang in LANGS:
                if lang not in group:
                    warnings.append(f"{rel} has no {lang} version")

    for p in pages:
        doc = "{{partial:head}}{{partial:header}}" + p["body"].strip("\n") + "\n{{partial:footer}}"
        target = SITE_DIR / p["out"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(doc, p, by_rel[p["rel"]]))
        print(f"  {p['out']}")

    # A front page with its own address is listed in that address's sitemap.
    listed = [g for g in by_rel.values() if not any(p.get("noindex") or (p["hub"] and sections[p["section"]]["live"]) for p in g.values())]
    (SITE_DIR / "sitemap.xml").write_text(sitemap(listed))
    print(f"  sitemap.xml ({sum(len(g) for g in listed)} pages)")
    for section in sections:
        write_site(section, pages, by_rel)
    llms_txt([p for p in pages if not p.get("noindex")])
    for w in sorted(set(warnings)):
        print("  ! " + w)


if __name__ == "__main__":
    build()
