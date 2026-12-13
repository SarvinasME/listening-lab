#!/usr/bin/env python3
"""Make an episode's listener extras from its script and rendered parts:
  - MP3 with embedded ID3 chapters (Apple Podcasts reads these)
  - WebVTT transcript with speaker tags (for the podcast:transcript tag)
  - chapters.json fragment (start seconds + titles) for episodes.json

python3 episode_assets.py SCRIPT.txt PARTS_DIR FULL.mp3 OUT_PREFIX --chapter 1="Cold open" --chapter 12="..."
PARTS_DIR is the renderer's *_parts folder (part01.mp3 ...). Times inside a part are estimated from
characters per turn, so cues and chapters can be a few seconds off.
"""
import argparse, json, re, subprocess

MAX_WORDS, MAX_VOICES = 900, 40  # must match listening_lab_render.py batching


def turns_of(path):
    out = []
    for b in open(path, encoding="utf-8").read().strip().split("\n\n"):
        m = re.match(r"^([A-Z][A-Z0-9_-]*): (.+)$", b.strip(), re.S)
        out.append((m.group(1).title(), " ".join(m.group(2).split())))
    return out


def batches(turns):
    b, w = [], 0
    for i, (_, t) in enumerate(turns):
        n = len(t.split())
        if b and (w + n > MAX_WORDS or len(b) >= MAX_VOICES):
            yield b; b, w = [], 0
        b.append(i); w += n
    if b:
        yield b


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p]).decode())


def ts(s, vtt=True):
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h:02d}:{m:02d}:{s % 60:06.3f}" if vtt else f"{h:02d}:{m:02d}:{int(s % 60):02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("parts"); ap.add_argument("mp3"); ap.add_argument("out")
    ap.add_argument("--chapter", action="append", default=[])
    ap.add_argument("--title", default=""); ap.add_argument("--artist", default="")
    ap.add_argument("--intro", help="spoken ID clip (MP3) to prepend, e.g. for a script written before ID lines")
    ap.add_argument("--intro-cue", default="", help="Speaker=text of the intro, for the transcript")
    a = ap.parse_args()
    turns = turns_of(a.script)
    src, offset = a.mp3, 0.0
    if a.intro:  # intro + 0.6 s pause + episode, re-encoded once
        src = a.out + ".joined.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.intro, "-f", "lavfi", "-t", "0.6", "-i",
                        "anullsrc=r=44100:cl=mono", "-i", a.mp3, "-filter_complex",
                        "[0:a]aresample=44100,aformat=channel_layouts=mono[a0];[2:a]aresample=44100[a2];"
                        "[a0][1:a][a2]concat=n=3:v=0:a=1[o]", "-map", "[o]",
                        "-b:a", "96k", "-ac", "1", src], check=True)
        offset = dur(src) - dur(a.mp3)
    start, t0 = {}, offset
    for n, b in enumerate(batches(turns), 1):
        d = dur(f"{a.parts}/part{n:02d}.mp3")
        chars = sum(len(turns[i][1]) for i in b)
        t = t0
        for i in b:
            start[i] = t
            t += d * len(turns[i][1]) / chars
        t0 += d
    total = dur(src)
    ends = {i: (start[i + 1] if i + 1 in start else total) for i in start}

    cues = ["WEBVTT", ""]
    if a.intro_cue:
        spk, text = a.intro_cue.split("=", 1)
        cues += [f"{ts(0)} --> {ts(offset)}", f"<v {spk}>{text}", ""]
    for i, (spk, text) in enumerate(turns):
        sents = re.split(r"(?<=[.?!])\s+", text)
        s0, span, tot = start[i], ends[i] - start[i], len(text)
        for s in sents:
            s1 = s0 + span * (len(s) + 1) / (tot + 1)
            cues += [f"{ts(s0)} --> {ts(min(s1, ends[i]))}", f"<v {spk}>{s}", ""]
            s0 = s1
    open(a.out + ".vtt", "w", encoding="utf-8").write("\n".join(cues))

    chaps = sorted((int(k), v) for k, v in (c.split("=", 1) for c in a.chapter))
    marks = [(round(start[k - 1]), title) for k, title in chaps]
    if marks:
        marks[0] = (0, marks[0][1])
    meta = [";FFMETADATA1", f"title={a.title}", f"artist={a.artist}"]
    for j, (s, title) in enumerate(marks):
        e = marks[j + 1][0] if j + 1 < len(marks) else total
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(s*1000)}", f"END={int(e*1000)}", f"title={title}"]
    open(a.out + ".ffmeta", "w").write("\n".join(meta) + "\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", a.out + ".ffmeta",
                    "-map", "0:a", "-map_metadata", "1", "-map_chapters", "1", "-c", "copy",
                    "-id3v2_version", "3", a.out + ".mp3"], check=True)
    json.dump([[s, t] for s, t in marks], open(a.out + ".chapters.json", "w"))
    print(f"{len(marks)} chapters, {sum(1 for c in cues if '-->' in c)} transcript cues, {total/60:.2f} min")


if __name__ == "__main__":
    main()
