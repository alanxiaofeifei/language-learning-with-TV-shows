"""Fetch or merge a range of items from an official YouTube playlist into WORKDIR/playlist.tsv.

Usage:
  python3 pipeline/multi/fetch_playlist_tsv.py SHOW_ID WORKDIR --playlist PLAYLIST_ID \
      --from 41 --to 100 [--json-file PATH] [--dry-run]

Appends missing (idx, youtubeId, durationSec) rows in order without overwriting existing rows or
duplicating video IDs. Reads JSON from `yt-dlp --flat-playlist -J` or from --json-file (offline tests).
Writes WORKDIR/playlist.tsv atomically (tmp + os.replace).
"""
import argparse, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg

VIDEO_ID_RE = re.compile(r"^[\w-]{11}$")


def parse_tsv(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 2 or not parts[0].strip().isdigit():
                continue
            idx = int(parts[0].strip())
            vid = parts[1].strip()
            dur = int(parts[2].strip()) if len(parts) > 2 and parts[2].strip().isdigit() else None
            rows.append((idx, vid, dur))
    return rows


def merge_playlist_rows(existing_rows, entries, start_idx=1, end_idx=None):
    """Merge flat-playlist entries (1-based positions) into existing_rows.

    Returns (merged_rows, added_count, skipped_invalid). Preserves existing rows unchanged and
    skips any candidate whose index or video ID is already present.
    """
    existing = list(existing_rows)
    seen_idx = {r[0] for r in existing}
    seen_ids = {r[1] for r in existing}
    added = 0
    invalid = 0
    for pos, entry in enumerate(entries or [], start=1):
        raw_idx = entry.get("playlist_index") if isinstance(entry, dict) else None
        idx = int(raw_idx) if isinstance(raw_idx, int) and raw_idx > 0 else pos
        if idx < start_idx:
            continue
        if end_idx is not None and idx > end_idx:
            continue
        vid = (entry.get("id") or "").strip() if isinstance(entry, dict) else ""
        if not VIDEO_ID_RE.fullmatch(vid):
            invalid += 1
            continue
        if idx in seen_idx or vid in seen_ids:
            continue
        raw_dur = entry.get("duration") if isinstance(entry, dict) else None
        dur = int(round(raw_dur)) if isinstance(raw_dur, (int, float)) and raw_dur > 0 else None
        existing.append((idx, vid, dur))
        seen_idx.add(idx)
        seen_ids.add(vid)
        added += 1
    existing.sort(key=lambda r: r[0])
    return existing, added, invalid


def write_tsv(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        for idx, vid, dur in rows:
            if dur is not None:
                f.write(f"{idx}\t{vid}\t{dur}\n")
            else:
                f.write(f"{idx}\t{vid}\n")
    os.replace(tmp, path)


def fetch_flat_playlist(playlist_id):
    url = f"https://www.youtube.com/playlist?list={playlist_id}"
    cmd = ["yt-dlp", "--flat-playlist", "-J", url]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("show")
    ap.add_argument("work")
    ap.add_argument("--playlist", required=True)
    ap.add_argument("--from", dest="start_idx", type=int, default=1)
    ap.add_argument("--to", dest="end_idx", type=int, default=None)
    ap.add_argument("--json-file", help="Read yt-dlp flat-playlist JSON from a local file")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    c = cfg(a.show)
    if c["source"] != "youtube-official":
        sys.exit("fetch_playlist_tsv is for youtube-official shows")
    if a.start_idx < 1 or (a.end_idx is not None and a.end_idx < a.start_idx):
        ap.error("invalid --from / --to range")

    if a.json_file:
        with open(a.json_file, encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = fetch_flat_playlist(a.playlist)

    entries = data.get("entries") if isinstance(data, dict) else (data if isinstance(data, list) else [])
    tsv_path = os.path.join(a.work, "playlist.tsv")
    existing = parse_tsv(tsv_path)
    merged, added, invalid = merge_playlist_rows(existing, entries, start_idx=a.start_idx, end_idx=a.end_idx)
    if not a.dry_run and added > 0:
        write_tsv(tsv_path, merged)
    print(json.dumps({
        "show": a.show,
        "existing": len(existing),
        "added": added,
        "invalid": invalid,
        "total": len(merged),
        "dryRun": bool(a.dry_run),
    }))


if __name__ == "__main__":
    main()
