#!/usr/bin/env python3
"""Rebuild feed.xml from episodes.json. Each episode's MP3 is a GitHub release asset (tag = episode id).
Add an episode: upload the MP3 to a release, append its entry to episodes.json, run this, commit, push.
Remove an episode: delete its release, remove its entry, run this, commit, push."""
import json
from email.utils import format_datetime
from datetime import datetime
from xml.sax.saxutils import escape

SITE = "https://sarvinasme.github.io/listening-lab"
REPO = "https://github.com/SarvinasME/listening-lab"
CREDIT = ("Adapted for private, noncommercial study. Source works keep their own licenses; "
          "see each episode's notes.")

eps = json.load(open("episodes.json"))
items = []
for e in sorted(eps, key=lambda e: e["published"], reverse=True):
    url = f"{REPO}/releases/download/{e['id']}/{e['file']}"
    secs = int(e["seconds"])
    items.append(f"""    <item>
      <title>{escape(e['title'])}</title>
      <description>{escape(e['description'])}</description>
      <enclosure url="{escape(url)}" length="{e['bytes']}" type="audio/mpeg"/>
      <guid isPermaLink="false">{escape(e['id'])}</guid>
      <pubDate>{format_datetime(datetime.fromisoformat(e['published']))}</pubDate>
      <itunes:duration>{secs // 60}:{secs % 60:02d}</itunes:duration>
      <itunes:episodeType>full</itunes:episodeType>
      <itunes:explicit>false</itunes:explicit>
    </item>""")

feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>The Listening Lab</title>
    <link>{SITE}/</link>
    <language>en-us</language>
    <description>Two-host study episodes that talk through books, manuals and reports. {escape(CREDIT)}</description>
    <copyright>{escape(CREDIT)}</copyright>
    <itunes:author>The Listening Lab</itunes:author>
    <itunes:image href="{SITE}/cover.png"/>
    <itunes:category text="Education"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:block>Yes</itunes:block>
{chr(10).join(items)}
  </channel>
</rss>
"""
open("feed.xml", "w", encoding="utf-8").write(feed)
print(f"feed.xml: {len(eps)} episode(s)")
