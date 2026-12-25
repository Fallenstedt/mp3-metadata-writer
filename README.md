# MP3 Batch Tag Tool

This tool deletes the old metadata from MP3 files. It downloads new data from the MusicBrainz database. It writes the new ID3 tags to the MP3 files. The tags are ID3v2.3 with UTF-16 text, so titles in all languages stay correct.

## Prerequisites
* You must install Python 3 on your computer.
* The MP3 file names must start with a track number.
* Put an optional cover art image in the directory with the MP3 files. The default name is `cover.jpg`. The tool uses this file if it cannot download cover art from the database.

## Setup Instructions

1. Make a virtual environment:
   ```bash
   python3 -m venv venv
   ```

2. Start the virtual environment:
   * For macOS or Linux: `source venv/bin/activate`
   * For Windows (Command Prompt): `venv\Scripts\activate.bat`
   * For Windows (PowerShell): `venv\Scripts\Activate.ps1`

3. Install the software requirements:
   ```bash
   pip install -r requirements.txt
   ```

## Usage Instructions

1. Save the Python script with the name `tagger_mb.py`.
2. Open your command line interface.
3. Type the command with your directory path, the artist name, and the album name:

```bash
python tagger_mb.py /path/to/directory --artist "Big L" --album "Harlem's Finest"
```

To use a different cover art file name, type this command:
```bash
python tagger_mb.py /path/to/directory --artist "Big L" --album "Harlem's Finest" --cover "front_cover.png"
```

## Rewrite Metadata Tool

This tool reads the current metadata in the MP3 files. It changes the text format to Latin-1. The tool keeps the original cover art.

**Warning:** This tool can permanently lose characters. It replaces characters that are not in Latin-1 (for example, Japanese, Cyrillic, and some Polish letters) with "?". It also changes curly quotes and long dashes to plain ones. You do not need this tool to prevent the "null" error in the mp3_player app. The cause of that error was a defect in how the app read track numbers such as "1/13", not the text format. The app is now corrected.

```bash
python rewrite_latin.py /path/to/directory
```
