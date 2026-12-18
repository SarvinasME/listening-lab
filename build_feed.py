#!/usr/bin/env python3
"""Rebuild feed.xml and one web page per episode from show.json, series.json and episodes.json.
Each source (or bundle of sources) is a series = an Apple Podcasts season. Titles are generated:
"<SERIES> – Episode <n> of <total>: <name>" (bonus/trailer episodes: "<SERIES> – Bonus: <name>").
Every episode's notes lead with its source block (the episode's own "sources" list if given, else the
series'): content link, publication page, website, contact, license; missing fields are skipped. Publishing refuses to build a public feed if a series isn't marked shareable.
Episode files live in episodes/: <file>.mp3 (with ID3 chapters), <id>.vtt (transcript).
Add an episode: copy its MP3 and VTT into episodes/, add its entry to episodes.json, run this, commit, push.
Remove an episode: delete its files and entry, run this, commit, push."""
import json, html
from email.utils import format_datetime
from datetime import datetime
from xml.sax.saxutils import escape

show = json.load(open("show.json"))
SITE = show["site"]
series = json.load(open("series.json"))
eps = sorted(json.load(open("episodes.json")), key=lambda e: e["published"], reverse=True)
for e in eps:
    sr = series[e["series"]]
    if not show.get("block") and not sr.get("shareable"):
        raise SystemExit(f"Series {e['series']} is not cleared for public sharing; fix series.json or keep block on.")
    kind = e.get("type", "full")
    e["title"] = (f"{e['series']} – Episode {e['number']} of {sr['total']}: {e['name']}" if kind == "full"
                  else f"{e['series']} – {kind.title()}: {e['name']}")


def hms(s):
    s = int(s)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def sources_of(e):
    """An episode may list its own sources (multi-source seasons); otherwise the series' sources apply."""
    return e.get("sources") or series[e["series"]]["sources"]


def plain_credit(e):
    """Plain-text source credit that leads the description in apps that don't render HTML."""
    out = []
    for src in sources_of(e):
        links = [f"{src.get('content_label', 'Free PDF')}: {src['content']}" if src.get("content") else "",
                 f"Publisher website: {src['website']}" if src.get("website") else "",
                 f"Contact the publisher: {src['contact']}" if src.get("contact") else ""]
        out.append(f"Source: {src['title']} by {src['author']} ({src['publisher']}, {src['year']}). "
                   + " · ".join(x for x in links if x))
    return " ".join(out)


def notes_html(e, page):
    """Show notes as simple HTML that podcast apps display (p, ul, li, a)."""
    h = html.escape
    sr = series[e["series"]]
    parts = []  # source owner first, in Allen's layout: heading, citation, four links
    for src in sources_of(e):
        links = [f'<a href="{h(src["content"])}">{h(src.get("content_label", "Read the source"))}</a>' if src.get("content") else "",
                 f'<a href="{h(src["page"])}">Publication page</a>' if src.get("page") else "",
                 f'<a href="{h(src["website"])}">Publisher website</a>' if src.get("website") else "",
                 f'<a href="{h(src["contact"])}">Contact the publisher</a>' if src.get("contact") else ""]
        parts += [f"<p><b>Source</b><br><i>{h(src['title'])}</i> by {h(src['author'])} ({h(src['publisher'])}, {src['year']})<br>",
                  " · ".join(x for x in links if x) + "</p>"]
    parts += [f"<p>{h(e['summary'])}</p>", "<p><b>You'll learn to:</b></p><ul>"]
    parts += [f"<li>{h(x)}</li>" for x in e["learn"]] + ["</ul>", "<p><b>Chapters</b></p><p>"]
    parts += [f"{hms(s)} {h(t)}<br>" for s, t in e["chapters"]] + ["</p>", "<p><b>Takeaways</b></p><ul>"]
    parts += [f"<li>{h(x)}</li>" for x in e["takeaways"]] + ["</ul>", "<p><b>Test yourself</b> (answers on the episode page)</p><ol>"]
    parts += [f"<li>{h(q)}</li>" for q, _ in e["questions"]] + ["</ol>", "<p><b>Links</b></p><ul>"]
    parts += [f'<li><a href="{page}">Episode page with full transcript and answers</a></li>']
    parts += [f'<li><a href="{h(u)}">{h(t)}</a></li>' for t, u in e["links"]] + ["</ul>"]
    for src in sources_of(e):
        if src.get("license_url"):
            parts += [f"<p>{h(src['publisher'])}: {h(src.get('mail', ''))}. License: "
                      f'<a href="{h(src["license_url"])}">{h(src["license"])}</a></p>']
        elif src.get("license"):
            parts += [f"<p>{h(src['publisher'])}: {h(src['license'])}</p>"]
    parts += [f"<p>{h(sr['note'])}</p>", f"<p>{h(show['disclosure'])}</p>"]
    return "".join(parts)


def page_html(e, notes):
    cues, lines = open(f"episodes/{e['id']}.vtt", encoding="utf-8").read().split("\n\n")[1:], []
    prev = None
    for c in cues:
        rows = c.strip().split("\n")
        if len(rows) < 2 or not rows[1].startswith("<v "):
            continue
        spk, text = rows[1][3:].split(">", 1)
        if spk != prev:
            lines.append(f'<p><b>{html.escape(spk)}</b> <span class="t">{rows[0][:8]}</span><br>')
            prev = spk
        lines.append(html.escape(text) + " ")
    answers = "".join(f"<li><b>{html.escape(q)}</b><br>{html.escape(a)}</li>" for q, a in e["questions"])
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(e['title'])}</title>
<style>:root{{color-scheme:light dark}}body{{margin:0 auto;max-width:720px;padding:24px 18px;font:17px/1.6 Georgia,serif}}
h1{{font:700 30px/1.15 system-ui,sans-serif}}h2{{font:700 20px system-ui,sans-serif;margin-top:2em}}
.t{{font:13px system-ui,sans-serif;opacity:.6}}audio{{width:100%}}img{{width:120px;border-radius:12px}}</style></head><body>
<p><a href="{show.get('link', '../')}"><img src="../cover.jpg" alt="{html.escape(show['title'])}"></a></p><h1>{html.escape(e['title'])}</h1>
<audio controls preload="none" src="{html.escape(e['file'])}"></audio>
{notes}<h2>Answers</h2><ol>{answers}</ol><h2>Transcript</h2>{''.join(lines)}</p></body></html>"""


items = []
for e in eps:
    page = f"{SITE}/episodes/{e['id']}.html"
    notes = notes_html(e, page)
    open(f"episodes/{e['id']}.html", "w", encoding="utf-8").write(page_html(e, notes))
    items.append(f"""    <item>
      <title>{escape(e['title'])}</title>
      <link>{page}</link>
      <description>{escape(plain_credit(e) + ' ' + e['summary'])}</description>
      <content:encoded><![CDATA[{notes}]]></content:encoded>
      <enclosure url="{SITE}/episodes/{escape(e['file'])}" length="{e['bytes']}" type="audio/mpeg"/>
      <guid isPermaLink="false">{escape(e['id'])}</guid>
      <pubDate>{format_datetime(datetime.fromisoformat(e['published']))}</pubDate>
      <itunes:duration>{int(e['seconds'])}</itunes:duration>
      <itunes:season>{series[e['series']]['season']}</itunes:season>
      <itunes:episode>{e['number']}</itunes:episode>
      <itunes:episodeType>{e.get('type', 'full')}</itunes:episodeType>
      <itunes:explicit>false</itunes:explicit>
      <podcast:transcript url="{SITE}/episodes/{e['id']}.vtt" type="text/vtt"/>
    </item>""")

flags = "\n    <itunes:block>Yes</itunes:block>" if show.get("block") else ""
feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:podcast="https://podcastindex.org/namespace/1.0">
  <channel>
    <title>{escape(show['title'])}</title>
    <link>{show.get("link", SITE + "/")}</link>
    <language>en-us</language>
    <description>{escape(show['description'] + ' ' + show['disclosure'])}</description>
    <copyright>{escape(show['copyright'])}</copyright>
    <itunes:author>{escape(show['author'])}</itunes:author>
    <itunes:image href="{SITE}/cover.jpg"/>
    <itunes:category text="Education"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:type>{show.get('type', 'episodic')}</itunes:type>{flags}
{chr(10).join(items)}
  </channel>
</rss>
"""
open("feed.xml", "w", encoding="utf-8").write(feed)
print(f"feed.xml and {len(eps)} episode page(s) built")
