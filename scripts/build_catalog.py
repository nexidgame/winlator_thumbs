#!/usr/bin/env python3
"""Membangun catalog.json dari SteamGridDB berdasarkan games.txt.

Hanya menyimpan TAUTAN gambar (bukan salinan gambar). API key dibaca dari env SGDB_API_KEY
(simpan sebagai GitHub Secret, jangan ditulis di kode).
"""
import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API = "https://www.steamgriddb.com/api/v2"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAMES_FILE = os.path.join(ROOT, "games.txt")
OUT_FILE = os.path.join(ROOT, "catalog.json")
QUERY = "dimensions=920x430,460x215&types=static&nsfw=false&humor=false"


def api(path, key):
    """GET ke API; mengembalikan JSON atau None. Mengulang bila kena rate limit / error server."""
    for attempt in range(4):
        req = urllib.request.Request(
            API + path,
            headers={"Authorization": "Bearer " + key, "User-Agent": "game-cover-catalog/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 * (attempt + 1))
                continue
            print("  HTTP %s untuk %s" % (e.code, path))
            return None
        except Exception:
            time.sleep(2 * (attempt + 1))
    return None


def norm(s):
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"[\u2122\u00ae\u00a9]", "", s)
    s = re.sub(r"[^\w]+", " ", s)
    return " ".join(t for t in s.split() if t != "the")


def parse_line(line):
    parts = [p.strip() for p in line.split("|")]
    entry = {"title": parts[0], "aliases": [], "exe": [], "steam": 0, "sgdb": 0, "year": 0}
    for p in parts[1:]:
        k, _, v = p.partition(":")
        k, v = k.strip().lower(), v.strip()
        if k in ("steam", "sgdb", "year") and v.isdigit():
            entry[k] = int(v)
        elif k == "alias":
            entry["aliases"] = [x.strip() for x in v.split(";") if x.strip()]
        elif k == "exe":
            entry["exe"] = [x.strip().lower() for x in v.split(";") if x.strip()]
    return entry


def year_of(game):
    rd = game.get("release_date")
    if not rd:
        return 0
    try:
        return datetime.fromtimestamp(int(rd), tz=timezone.utc).year
    except Exception:
        return 0


def search(entry, key):
    """Cari ID game di SteamGridDB: nama sama persis (+ tahun / verified), kalau tidak ada ambil yang paling mirip."""
    data = api("/search/autocomplete/" + urllib.parse.quote(entry["title"]), key)
    games = (data or {}).get("data") or []
    if not games:
        return 0
    want = norm(entry["title"])
    exact = [g for g in games if norm(g.get("name")) == want]
    pool = exact or []
    if not pool:
        scored = sorted(games, key=lambda g: difflib.SequenceMatcher(None, want, norm(g.get("name"))).ratio(), reverse=True)
        top = scored[0]
        if difflib.SequenceMatcher(None, want, norm(top.get("name"))).ratio() < 0.85:
            return 0
        pool = [top]
    if entry["year"]:
        by_year = [g for g in pool if year_of(g) == entry["year"]]
        if by_year:
            pool = by_year
        elif len(pool) > 1:
            print("  ! tahun %s tidak ditemukan di hasil; beberapa kandidat: %s" %
                  (entry["year"], ", ".join("%s (id %s, %s)" % (g.get("name"), g.get("id"), year_of(g) or "?") for g in pool[:5])))
    verified = [g for g in pool if g.get("verified")]
    chosen = (verified or pool)[0]
    if len(pool) > 1 and not entry["year"]:
        print("  ! %d kandidat bernama sama, dipakai id %s. Pakai 'sgdb:ID' atau 'year:' untuk memastikan." % (len(pool), chosen.get("id")))
    return int(chosen["id"])


def best_grid(data):
    grids = [g for g in ((data or {}).get("data") or []) if not g.get("nsfw") and not g.get("humor") and g.get("url")]
    for size in ((920, 430), (460, 215)):
        for g in grids:
            if (g.get("width"), g.get("height")) == size:
                return g
    return grids[0] if grids else None


def resolve(entry, key):
    grid = None
    sgdb = entry["sgdb"]
    if entry["steam"]:
        grid = best_grid(api("/grids/steam/%d?%s" % (entry["steam"], QUERY), key))
    if not grid:
        if not sgdb:
            sgdb = search(entry, key)
        if sgdb:
            grid = best_grid(api("/grids/game/%d?%s" % (sgdb, QUERY), key))
    return grid, sgdb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="ambil ulang semua cover (abaikan cache)")
    args = ap.parse_args()

    key = os.environ.get("SGDB_API_KEY", "").strip()
    if not key:
        print("SGDB_API_KEY belum diisi (GitHub > Settings > Secrets and variables > Actions).")
        return 1

    old = {}
    old_updated = 0
    if os.path.isfile(OUT_FILE):
        try:
            prev = json.load(open(OUT_FILE, encoding="utf-8"))
            old_updated = int(prev.get("updatedMs", 0))
            old = {g.get("src"): g for g in prev.get("games", []) if g.get("src")}
        except Exception:
            pass

    games = []
    failed = []
    with open(GAMES_FILE, encoding="utf-8") as f:
        lines = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]

    for line in lines:
        entry = parse_line(line)
        print("- " + entry["title"])
        if not args.refresh and line in old and old[line].get("cover"):
            games.append(old[line])
            print("  (pakai cache)")
            continue
        grid, sgdb = resolve(entry, key)
        time.sleep(0.4)
        if not grid:
            failed.append(entry["title"])
            print("  ! cover tidak ditemukan")
            continue
        games.append({
            "title": entry["title"],
            "year": entry["year"],
            "steam": entry["steam"],
            "sgdb": sgdb,
            "aliases": entry["aliases"],
            "exe": entry["exe"],
            "cover": grid["url"],
            "thumb": grid.get("thumb", ""),
            "src": line,
        })
        print("  ok -> " + grid["url"])

    games.sort(key=lambda g: g["title"].lower())
    changed = [g for g in games] != [g for g in (json.load(open(OUT_FILE, encoding="utf-8")).get("games", []) if os.path.isfile(OUT_FILE) else [])]
    result = {
        "version": 1,
        "updatedMs": int(time.time() * 1000) if changed else old_updated,
        "games": games,
    }
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
        f.write("\n")

    print("\nSelesai: %d game masuk katalog, %d gagal." % (len(games), len(failed)))
    if failed:
        print("Gagal: " + ", ".join(failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
