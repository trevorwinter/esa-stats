"""
Builds stats.png for the EverySportsAnime MyAnimeList profile.

Pulls the public anime list, counts Completed entries in each tracked genre,
compares them to how many anime MAL lists in that genre, and draws a banner
on top of bg.png (the patterned art drawn from art/bg.html).
"""
import datetime
import json
import os
import re
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------- Settings ----------
USERNAME = "EverySportsAnime"
# (label shown on the banner, MAL genre id, progress bar color)
TRACKED = [
    ("Sports Anime", 30, (233, 196, 106)),   # gold
    ("Yaoi Anime", 28, (111, 179, 232)),     # MAL genre: Boys Love, blue
    ("Yuri Anime", 26, (240, 139, 180)),     # MAL genre: Girls Love, pink
]
WATCHED_STATUSES = {2}    # 1 Watching, 2 Completed, 3 On-Hold, 4 Dropped, 6 Plan to Watch
TITLE = "Every Sports Anime Tracker"
WIDTH, HEIGHT = 900, 392
NAVY = (12, 32, 62)
ACCENT = (255, 255, 255)
BAR_BG = (255, 255, 255, 60)
TIMEZONE = "America/Chicago"
# "Last completed" line: newest Completed entry in this genre, skipping these genres
LAST_GENRE = 30           # Sports
LAST_SKIP_GENRES = {12}   # Hentai
# How much navy to blend over bg.jpg/bg.png (0 = none, use for pre-designed art; ~0.6 for photos)
BG_WASH = 0.0
# ------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(HERE, "fonts", "RobotoSlab.ttf")
HEADERS = {"User-Agent": "Mozilla/5.0 (EverySportsAnime stats banner)"}


def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8")
        except Exception as e:
            if attempt == 3:
                raise
            print(f"Retrying {url}: {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))


def user_list():
    items, offset = [], 0
    while True:
        page = json.loads(get(
            f"https://myanimelist.net/animelist/{USERNAME}/load.json?status=7&offset={offset}"))
        items += page
        if len(page) < 300:
            return items
        offset += 300
        time.sleep(2)


def genre_totals():
    html = get("https://myanimelist.net/anime.php")
    totals = {}
    for _, gid, _c in TRACKED:
        m = re.search(rf'/anime/genre/{gid}/[^"]*"[^>]*>[^<(]*\(([\d,]+)\)', html)
        if not m:
            raise RuntimeError(f"Could not find the total for genre {gid}")
        totals[gid] = int(m.group(1).replace(",", ""))
    return totals


FONT_URL = "https://raw.githubusercontent.com/google/fonts/main/apache/robotoslab/RobotoSlab%5Bwght%5D.ttf"


def ensure_font():
    if not os.path.exists(FONT_PATH):
        os.makedirs(os.path.dirname(FONT_PATH), exist_ok=True)
        req = urllib.request.Request(FONT_URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=60) as r, open(FONT_PATH, "wb") as f:
            f.write(r.read())


def font(size, weight="Bold"):
    f = ImageFont.truetype(FONT_PATH, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def background():
    for name in ("bg.jpg", "bg.jpeg", "bg.png"):
        path = os.path.join(HERE, name)
        if os.path.exists(path):
            img = Image.open(path).convert("RGB")
            # cover-crop to the banner size
            scale = max(WIDTH / img.width, HEIGHT / img.height)
            img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
            left = (img.width - WIDTH) // 2
            top = (img.height - HEIGHT) // 2
            img = img.crop((left, top, left + WIDTH, top + HEIGHT))
            if BG_WASH > 0:
                # navy wash so white text stays readable on a photo
                img = img.filter(ImageFilter.GaussianBlur(1.5))
                img = Image.blend(img, Image.new("RGB", (WIDTH, HEIGHT), NAVY), BG_WASH)
            return img
    return Image.new("RGB", (WIDTH, HEIGHT), NAVY)


def last_completed(items):
    def has(e, gid):
        return any(g.get("id") == gid for g in (e.get("genres") or []))

    def finish_key(e):
        # MAL gives finish dates as MM-DD-YY; ties go to the most recently edited entry
        m = re.match(r"(\d{2})-(\d{2})-(\d{2})$", e.get("finish_date_string") or "")
        date = (2000 + int(m.group(3)), int(m.group(1)), int(m.group(2))) if m else (0, 0, 0)
        return (date, e.get("updated_at") or 0)

    pool = [e for e in items
            if e.get("status") == 2 and has(e, LAST_GENRE)
            and not any(has(e, g) for g in LAST_SKIP_GENRES)]
    if not pool:
        return None
    e = max(pool, key=finish_key)
    (y, mo, _d), _ = finish_key(e)
    when = f" ({datetime.date(y, mo, 1).strftime('%B %Y')})" if y else ""
    return f"{e.get('anime_title')}{when}"


def draw_banner(rows, out_path, last=None):
    img = background().convert("RGBA")
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    pad = 36
    d.text((pad, 26), TITLE, font=font(30), fill=ACCENT)
    now = datetime.datetime.now(ZoneInfo(TIMEZONE))
    stamp = f"Updated {now.strftime('%B')} {now.day}, {now.year}"
    sf = font(15, "Regular")
    sw = d.textlength(stamp, font=sf)
    d.text((WIDTH - pad - sw, 38), stamp, font=sf, fill=(255, 255, 255, 190))
    d.line((pad, 76, WIDTH - pad, 76), fill=(255, 255, 255, 90), width=1)

    top, row_h = 98, 74
    label_f, num_f, pct_f = font(19, "Regular"), font(19, "Bold"), font(26, "Bold")
    bar_x0, bar_x1 = pad, WIDTH - pad - 120
    for i, (label, watched, total, color) in enumerate(rows):
        y = top + i * row_h
        pct = watched / total * 100 if total else 0
        d.text((pad, y), label, font=label_f, fill=ACCENT)
        lw = d.textlength(label + "  ", font=label_f)
        d.text((pad + lw, y), f"{watched:02d} / {total}", font=num_f, fill=ACCENT)
        pct_txt = f"{pct:.2f}%"
        pw = d.textlength(pct_txt, font=pct_f)
        d.text((WIDTH - pad - pw, y + 10), pct_txt, font=pct_f, fill=ACCENT)
        by = y + 32
        d.rounded_rectangle((bar_x0, by, bar_x1, by + 12), radius=6, fill=BAR_BG)
        fill_w = max(12, (bar_x1 - bar_x0) * min(pct, 100) / 100)
        d.rounded_rectangle((bar_x0, by, bar_x0 + fill_w, by + 12), radius=6, fill=color)

    if last:
        ly = top + len(rows) * row_h + 4
        d.line((pad, ly, WIDTH - pad, ly), fill=(255, 255, 255, 90), width=1)
        lab = "Last Sports Anime Completed  "
        d.text((pad, ly + 16), lab, font=label_f, fill=(255, 255, 255, 200))
        lx = pad + d.textlength(lab, font=label_f)
        title_f = num_f
        # shrink long titles so they fit on one line
        size = 19
        while d.textlength(last, font=title_f) > WIDTH - pad - lx and size > 12:
            size -= 1
            title_f = font(size, "Bold")
        d.text((lx, ly + 16 + (19 - size) // 2), last, font=title_f, fill=ACCENT)

    Image.alpha_composite(img, layer).convert("RGB").save(out_path, optimize=True)


STATE_PATH = os.path.join(HERE, "state", "sports_state.json")
ALERT_PATH = os.path.join(HERE, "alert.md")
SPORTS_TAG = "sports"


def mal_link(aid, title):
    return f"[{title}](https://myanimelist.net/anime/{aid})"


def check_changes(items):
    """Compare Completed entries with yesterday's snapshot and write alert.md if anything changed.

    Alerts:
      1. A completed anime was removed from MAL's Sports genre.
      2. A completed anime was added to MAL's Sports genre.
      3. Your Sports tag and MAL's Sports genre disagree on a completed anime
         (only flagged when it first happens, not every day).
    """
    now = {}
    for e in items:
        if e.get("status") != 2:
            continue
        tags = [t.strip().lower() for t in (e.get("tags") or "").split(",")]
        now[str(e["anime_id"])] = {
            "title": e.get("anime_title"),
            "genre": any(g.get("id") == LAST_GENRE for g in (e.get("genres") or [])),
            "tagged": SPORTS_TAG in tags,
        }

    first_run = not os.path.exists(STATE_PATH)
    before = {}
    if not first_run:
        with open(STATE_PATH, encoding="utf-8") as f:
            before = json.load(f)

    removed, added, mismatched = [], [], []
    for aid, cur in sorted(now.items(), key=lambda kv: (kv[1]["title"] or "").lower()):
        old = before.get(aid)
        if old is not None:
            if old["genre"] and not cur["genre"]:
                removed.append((aid, cur))
            elif not old["genre"] and cur["genre"]:
                added.append((aid, cur))
        was_mismatched = old is not None and old["genre"] != old["tagged"]
        flipped = old is not None and old["genre"] != cur["genre"]  # already listed above
        if cur["genre"] != cur["tagged"] and not was_mismatched and not flipped:
            mismatched.append((aid, cur))

    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(now, f, indent=1, sort_keys=True, ensure_ascii=False)

    if not (removed or added or mismatched):
        print("No genre or tag changes.")
        return

    lines = []
    if first_run:
        lines.append("This is the first check, so the tag list below covers everything that disagrees today. "
                     "From now on you'll only hear about new changes.\n")
    if removed:
        lines.append(f"## Removed from Sports on MAL ({len(removed)})")
        lines.append("These completed anime are no longer listed as Sports, so they dropped out of your count.\n")
        lines += [f"- {mal_link(a, c['title'])}" for a, c in removed]
        lines.append("")
    if added:
        lines.append(f"## Added to Sports on MAL ({len(added)})")
        lines.append("These completed anime are now listed as Sports, so they were added to your count.\n")
        lines += [f"- {mal_link(a, c['title'])}" for a, c in added]
        lines.append("")
    if mismatched:
        untagged = [(a, c) for a, c in mismatched if c["genre"] and not c["tagged"]]
        extra = [(a, c) for a, c in mismatched if c["tagged"] and not c["genre"]]
        lines.append(f"## Tag and genre disagree ({len(mismatched)})")
        if untagged:
            lines.append("\nMAL lists these as Sports, but they don't have your Sports tag:\n")
            lines += [f"- {mal_link(a, c['title'])}" for a, c in untagged]
        if extra:
            lines.append("\nThese have your Sports tag, but MAL doesn't list them as Sports:\n")
            lines += [f"- {mal_link(a, c['title'])}" for a, c in extra]
        lines.append("")

    parts = []
    if removed:
        parts.append(f"{len(removed)} removed from Sports")
    if added:
        parts.append(f"{len(added)} added to Sports")
    if mismatched:
        parts.append(f"{len(mismatched)} tag mismatch" + ("es" if len(mismatched) != 1 else ""))
    title = "MAL change: " + ", ".join(parts)
    with open(ALERT_PATH, "w", encoding="utf-8") as f:
        f.write(title + "\n" + "\n".join(lines))
    print(title)


def main():
    ensure_font()
    items = user_list()
    totals = genre_totals()
    rows = []
    for label, gid, color in TRACKED:
        watched = sum(
            1 for e in items
            if e.get("status") in WATCHED_STATUSES
            and any(g.get("id") == gid for g in (e.get("genres") or []))
        )
        rows.append((label, watched, totals[gid], color))
        print(f"{label}: {watched}/{totals[gid]} ({watched / totals[gid] * 100:.2f}%)")
    last = last_completed(items)
    print(f"Last completed: {last}")
    draw_banner(rows, os.path.join(HERE, "stats.png"), last)
    check_changes(items)


if __name__ == "__main__":
    main()
