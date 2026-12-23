import os
import re
import argparse
import musicbrainzngs
from mutagen.id3 import ID3, TIT2, TRCK, TALB, TPE1, APIC

# MusicBrainz API requires setting a unique user-agent
musicbrainzngs.set_useragent("MP3BatchTagger", "1.0", "contact@example.com")

# MusicBrainz titles commonly use "smart" punctuation outside Latin-1
# (curly quotes, en/em dashes, ellipsis). Map those down to Latin-1-safe
# equivalents so writing ID3 tags with encoding=0 doesn't crash.
_LATIN1_PUNCTUATION_MAP = {
    '‘': "'", '’': "'",  # ' '
    '“': '"', '”': '"',  # " "
    '–': '-', '—': '-',  # – —
    '…': '...',                # …
}

def to_latin1_safe(text):
    for fancy, plain in _LATIN1_PUNCTUATION_MAP.items():
        text = text.replace(fancy, plain)
    return text.encode('latin-1', errors='replace').decode('latin-1')

def fetch_album_metadata(artist, album, track_count_hint=None):
    print(f"Searching MusicBrainz for '{album}' by '{artist}'...")
    result = musicbrainzngs.search_releases(artist=artist, release=album, limit=10)
    release_list = result.get('release-list', [])

    if not release_list:
        raise ValueError(f"No release found for artist '{artist}' and album '{album}'.")

    chosen = release_list[0]
    if track_count_hint:
        for candidate in release_list:
            info = musicbrainzngs.get_release_by_id(candidate['id'], includes=['recordings', 'media'])
            n = sum(len(m.get('track-list', [])) for m in info['release'].get('medium-list', []))
            if n == track_count_hint:
                chosen = candidate
                break

    release_id = chosen['id']
    release_title = chosen['title']
    release_group_id = chosen.get('release-group', {}).get('id')

    # Fetch full tracklist details
    release_info = musicbrainzngs.get_release_by_id(release_id, includes=['recordings', 'media'])
    tracks = {}

    for medium in release_info['release'].get('medium-list', []):
        for track in medium.get('track-list', []):
            track_num = int(track['position'])
            track_title = track['recording']['title']
            tracks[track_num] = track_title

    # Fetch front cover art from Cover Art Archive. A specific release often
    # has no scanned cover even when its release-group does, so fall back
    # to the release-group's front image before giving up.
    cover_data = None
    try:
        print("Downloading cover art from Cover Art Archive...")
        cover_data = musicbrainzngs.get_front_image(release_id)
    except Exception:
        if release_group_id:
            try:
                cover_data = musicbrainzngs.get_release_group_image_front(release_group_id)
            except Exception:
                pass
    if not cover_data:
        print("No front cover art found on Cover Art Archive.")

    return tracks, cover_data, release_title

def derive_title_from_filename(filename, artist):
    name = os.path.splitext(filename)[0]
    name = re.sub(r'^\d+\s*[-.]?\s*', '', name)
    prefix = f"{artist} - "
    if name.lower().startswith(prefix.lower()):
        name = name[len(prefix):]
    # Undo fullwidth punctuation substitutions some libraries use to dodge
    # filesystem-reserved characters (e.g. "20／20" -> "20/20"); ID3 tags
    # don't share that restriction.
    fullwidth_map = {'／': '/', '＼': '\\', '：': ':', '＊': '*', '？': '?', '＂': '"', '＜': '<', '＞': '>', '｜': '|'}
    for fw, normal in fullwidth_map.items():
        name = name.replace(fw, normal)
    return name.strip()


def process_directory(directory, artist, album, local_cover, keep_titles=False):
    mp3_files = sorted(f for f in os.listdir(directory) if f.lower().endswith('.mp3'))
    tracks, mb_cover_data, official_album_title = fetch_album_metadata(artist, album, track_count_hint=len(mp3_files))

    # Fall back to local cover if MusicBrainz has no cover art
    cover_data = mb_cover_data
    if not cover_data and local_cover:
        local_cover_path = os.path.join(directory, local_cover)
        if os.path.exists(local_cover_path):
            print(f"Using local cover art file: {local_cover}")
            with open(local_cover_path, 'rb') as f:
                cover_data = f.read()

    pattern = re.compile(r'^(\d+)', re.IGNORECASE)
    total_tracks = len(mp3_files)
    official_album_title = to_latin1_safe(official_album_title)
    artist = to_latin1_safe(artist)

    for filename in mp3_files:
        match = pattern.match(filename)
        if not match:
            print(f"Skipping {filename}: Could not extract track number from filename prefix.")
            continue

        track_num = int(match.group(1))
        if track_num not in tracks:
            print(f"Skipping {filename}: Track number {track_num} not found in MusicBrainz release.")
            continue

        title = derive_title_from_filename(filename, artist) if keep_titles else tracks[track_num]
        title = to_latin1_safe(title)
        file_path = os.path.join(directory, filename)

        # Clear existing tags
        try:
            audio = ID3(file_path)
            audio.delete()
        except Exception:
            pass

        # Write new tags using Latin-1 (encoding=0) so the MP3 player reads them
        # correctly instead of rendering 'null' (it doesn't handle UTF-16 tags).
        tags = ID3()
        tags.add(TIT2(encoding=0, text=[title]))
        tags.add(TRCK(encoding=0, text=[f"{track_num}/{total_tracks}"]))
        tags.add(TALB(encoding=0, text=[official_album_title]))
        tags.add(TPE1(encoding=0, text=[artist]))

        if cover_data:
            tags.add(APIC(
                encoding=0, # Latin-1 is safe for the description field in APIC
                mime='image/jpeg',
                type=3,
                desc='Cover',
                data=cover_data
            ))

        tags.save(file_path, v2_version=3)
        print(f"Updated Track {track_num}: {title}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tag MP3s using MusicBrainz API.")
    parser.add_argument("directory", help="Path to the album directory")
    parser.add_argument("--artist", required=True, help="Artist name")
    parser.add_argument("--album", required=True, help="Album name")
    parser.add_argument("--cover", default="cover.jpg", help="Fallback local cover art filename")
    parser.add_argument("--keep-titles", action="store_true",
                         help="Derive track titles from the local filenames instead of MusicBrainz "
                              "recording titles (keeps things like '(Ft. ...)' credits intact)")

    args = parser.parse_args()
    process_directory(args.directory, args.artist, args.album, args.cover, keep_titles=args.keep_titles)
