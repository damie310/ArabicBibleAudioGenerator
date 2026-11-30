# Arabic Bible Audio Generator

Generate chapter-by-chapter Arabic MP3 narration from any translation represented in the supported JSON format. Includes a Tkinter audio generator, Windows command builder, and PDF/EPUB-to-JSON converter.

## Installation (Windows)

Install Python 3.10 or newer from python.org (enable Add Python to PATH). Extract this repository, open its folder in VS Code, and run:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe audio_generator.py
```

Alternatively use `python -m pip install -r requirements.txt` and `python audio_generator.py` without a virtual environment. Tkinter is included with standard Windows Python; on Linux install your distribution's python3-tk package. On macOS/Linux use `.venv/bin/python` instead. The command builder targets Windows; use the active environment when copying commands.

## Generate audio

1. Put your Bible JSON in `bibles/` (or choose any location).
2. Launch `python audio_generator.py` and select the JSON file.
3. Choose Single book, Multiple books (click each desired book), or Whole Bible. Single book also allows one chapter.
4. Select an Arabic voice and speed (0.80 = 80% of normal). Default: ar-SA-HamedNeural.
5. Choose an output folder or accept `audio/<JSON filename without extension>/`.
6. Click Generate audio or Copy command to run in a terminal.

Edge TTS needs internet access, sends narration text to the service, and may throttle requests. No API key is required by this client. Pronunciation is not guaranteed, especially for unvowelled text or biblical names. Do not run two generators against the same output directory simultaneously.

```powershell
python audio_generator.py --json bibles/arbnav.json --list
python audio_generator.py --json bibles/arbnav.json --book Genesis --chapter 1
python audio_generator.py --json bibles/arbnav.json --book Genesis --book Exodus
python audio_generator.py --json bibles/arbnav.json --book all --speed 0.8
```

Output: `audio/arbnav/01 - Genesis/Genesis_001.mp3`. Standard English book names use Protestant canonical numbering; other names/canons use JSON insertion order. Existing nonempty MP3s are skipped (not decoded or checked for corruption). Empty files are regenerated. Partial downloads use `.part` files. Legacy unnumbered folders migrate when processed. To reuse old NAV audio, explicitly choose your previous NAV_Audio folder. Use a separate output folder for each translation or voice/speed combination; otherwise existing files will be reused. Delete a specific MP3 to regenerate it.

## Convert PDF or EPUB

Run `python converter.py` to open the converter. Browse for a source and output JSON, select Auto or References mode, then click Convert to JSON. The converter will not overwrite an existing file.

```powershell
python converter.py my-bible.epub bibles/my-bible.json
python converter.py my-bible.pdf bibles/my-bible.json --mode references
python converter.py my-bible.pdf extracted.txt --extract-text
python converter.py extracted.txt bibles/my-bible.json --mode references
```

Auto supports eBible-style EPUBs with standard book-code filenames and verse span IDs (tested on NAV). Combined verse ranges are stored under the first verse number without duplicating text. Other EPUBs and text-based PDFs use reference-labelled lines, e.g. `Genesis 1:1 Arabic text` or `التكوين ١:١ Arabic text`. Wrapped lines are appended to the previous verse. Arabic and Persian digits are accepted in references. For other layouts, export raw text, remove headers/footnotes and arrange one full reference per verse, then convert the edited TXT. Advanced users can customize the regex in the GUI or with `--pattern`; it must have named groups book, chapter, verse, text. Scanned PDFs require external OCR first. PDF extraction can reorder Arabic text, and arbitrary layouts cannot be reliably parsed automatically. Always compare verse counts, order, vowel marks, and sample passages against the source before generating audio. A successful conversion does not prove completeness.

## JSON format

UTF-8 object of book names, chapter numbers and verse numbers, with Arabic strings as values. Chapter strings are also accepted by the audio generator. Use unique positive numeric chapter/verse keys and filesystem-safe book names. Keep books in desired order. See `examples/demo.json` for synthetic text (not a Bible translation).

## Troubleshooting

- GUI does not open: run `python -m tkinter` and launch from a terminal to see errors.
- Module not found: install requirements with the same Python interpreter used to launch the program.
- No references matched: export text and adapt the layout as described above.
- Audio fails: check internet access, voice availability and service throttling. Retry later; completed files are skipped.

## GitHub upload

Create a new repository on GitHub, choose Add file > Upload files, and upload the contents of this folder (including hidden `.gitignore`), not the ZIP itself. Alternatively initialize Git locally and push to your new repository. The ignore file excludes local Bible sources, generated audio, virtual environments and caches. Only publish Bible texts/audio when you have permission from the rights holder. No full translation is bundled in this public-ready package; use your own source files. No software license is selected; choose one before inviting reuse or contributions. PyMuPDF has its own licensing terms (AGPL/commercial); review dependency licenses before distribution.
