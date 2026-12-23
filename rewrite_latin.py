import os
import argparse
from mutagen.id3 import ID3, TIT2, TRCK, TALB, TPE1, APIC

# Existing tags may contain "smart" punctuation outside Latin-1 (curly
# quotes, en/em dashes, ellipsis). Map those down to Latin-1-safe
# equivalents so writing with encoding=0 doesn't crash.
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

def rewrite_metadata(directory):
    for filename in sorted(os.listdir(directory)):
        if not filename.lower().endswith('.mp3'):
            continue

        file_path = os.path.join(directory, filename)
        
        try:
            audio = ID3(file_path)
        except Exception:
            print(f"Skipping {filename}: Could not read ID3 tags.")
            continue

        title = audio.get('TIT2').text[0] if audio.get('TIT2') else None
        track = audio.get('TRCK').text[0] if audio.get('TRCK') else None
        album = audio.get('TALB').text[0] if audio.get('TALB') else None
        artist = audio.get('TPE1').text[0] if audio.get('TPE1') else None
        
        apic_frames = audio.getall('APIC')

        audio.delete()

        new_tags = ID3()

        if title:
            new_tags.add(TIT2(encoding=0, text=[to_latin1_safe(title)]))
        if track:
            new_tags.add(TRCK(encoding=0, text=[to_latin1_safe(track)]))
        if album:
            new_tags.add(TALB(encoding=0, text=[to_latin1_safe(album)]))
        if artist:
            new_tags.add(TPE1(encoding=0, text=[to_latin1_safe(artist)]))

        for apic in apic_frames:
            new_tags.add(APIC(
                encoding=0,
                mime=apic.mime,
                type=apic.type,
                desc=apic.desc,
                data=apic.data
            ))

        new_tags.save(file_path, v2_version=3)
        print(f"Rewrote metadata for: {filename}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rewrite MP3 metadata with Latin-1 encoding.")
    parser.add_argument("directory", help="Path to the directory containing MP3 files")
    
    args = parser.parse_args()
    rewrite_metadata(args.directory)
