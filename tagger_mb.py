import os
import re
import argparse
import musicbrainzngs
from mutagen.id3 import ID3, TIT2, TRCK, TALB, TPE1, APIC

# MusicBrainz API requires setting a unique user-agent
musicbrainzngs.set_useragent("MP3BatchTagger", "1.0", "contact@example.com")

def fetch_album_metadata(artist, album):
    print(f"Searching MusicBrainz for '{album}' by '{artist}'...")
    result = musicbrainzngs.search_releases(artist=artist, release=album, limit=5)
    release_list = result.get('release-list', [])

    if not release_list:
        raise ValueError(f"No release found for artist '{artist}' and album '{album}'.")

    release_id = release_list[0]['id']
    release_title = release_list[0]['title']
    
    # Fetch full tracklist details
    release_info = musicbrainzngs.get_release_by_id(release_id, includes=['recordings', 'media'])
    tracks = {}

    for medium in release_info['release'].get('medium-list', []):
        for track in medium.get('track-list', []):
            track_num = int(track['position'])
            track_title = track['recording']['title']
            tracks[track_num] = track_title

    # Fetch front cover art from Cover Art Archive
    cover_data = None
    try:
        print("Downloading cover art from Cover Art Archive...")
        cover_data = musicbrainzngs.get_front_image(release_id)
    except Exception:
        print("No front cover art found on Cover Art Archive.")

    return tracks, cover_data, release_title

def process_directory(directory, artist, album, local_cover):
    tracks, mb_cover_data, official_album_title = fetch_album_metadata(artist, album)

    # Fall back to local cover if MusicBrainz has no cover art
    cover_data = mb_cover_data
    if not cover_data and local_cover:
        local_cover_path = os.path.join(directory, local_cover)
        if os.path.exists(local_cover_path):
            print(f"Using local cover art file: {local_cover}")
            with open(local_cover_path, 'rb') as f:
                cover_data = f.read()

    pattern = re.compile(r'^(\d+)', re.IGNORECASE)

    for filename in sorted(os.listdir(directory)):
        if not filename.lower().endswith('.mp3'):
            continue

        match = pattern.match(filename)
        if not match:
            print(f"Skipping {filename}: Could not extract track number from filename prefix.")
            continue

        track_num = int(match.group(1))
        if track_num not in tracks:
            print(f"Skipping {filename}: Track number {track_num} not found in MusicBrainz release.")
            continue

        title = tracks[track_num]
        file_path = os.path.join(directory, filename)

        # Clear existing tags
        try:
            audio = ID3(file_path)
            audio.delete()
        except Exception:
            pass

        # Write new tags using UTF-16 (encoding=1) and list formatting to prevent 'null' rendering
        tags = ID3()
        tags.add(TIT2(encoding=1, text=[title]))
        tags.add(TRCK(encoding=1, text=[str(track_num)]))
        tags.add(TALB(encoding=1, text=[official_album_title]))
        tags.add(TPE1(encoding=1, text=[artist]))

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

    args = parser.parse_args()
    process_directory(args.directory, args.artist, args.album, args.cover)
