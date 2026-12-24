# Songs for You — send sheet

Live page: https://greyshirt-sal.github.io/a50-songs/
Repo: greyshirt-sal/a50-songs (public, GitHub Pages, branch master, root)
Built: 2026-12-24. Source: `C:\Users\salma\Desktop\Overflow desktop stuff\A50 Music`

## What to send

To the intermediary:

```
Hi — could you pass this on to her for me?

https://greyshirt-sal.github.io/a50-songs/

It's 20 songs, 76 minutes, one page. She taps a song and it plays straight away, no app and no sign in. If she wants to keep one, she taps the Save button next to it and it downloads to her phone.

Please send it as a link she can tap, not a screenshot, and not the file names.
```

Send the URL on its own line. Never as a screenshot, never as a file list.

## Caveat

On iPhone, Save drops the mp3 into the Files app, not Apple Music. It plays from there. Nothing to fix, just do not promise it appears in Music.

## How the page is made

- `build.py` reads the mp3s in the output folder, takes the title and art from each file, and writes `index.html`. Labels strip a leading `NN - ` prefix, so a song can be forced to the top with `00 - ` without showing the number.
- Art is the embedded cover, cropped square. A file with no cover gets a colour tile with its initial.
- Titles and order come from filenames. Rename a file, rebuild, push.

## Automatic publishing (installed 2026-12-24)

`watch.py` runs the whole chain on its own. Drop an mp3 into the source folder and it:

1. waits for the copy to finish (size must hold still),
2. stages it as `00 - <name>.mp3` so it lands at the top,
3. rebuilds the page, commits, pushes,
4. polls the live URL until the new title actually serves.

Delete a file from the source folder and the watcher takes it off the page.

- Started at logon by `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\a50-songs-watch.vbs` (pythonw, no window).
- One instance only, enforced by `.watch.lock`. Log: `watch.log`.
- To start it now without logging out: `cscript //nologo "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\a50-songs-watch.vbs"`
- To stop it for a while: `taskkill /IM pythonw.exe /F`, or rename the .vbs.
- Tracked state: `.watching.json` holds name → size:mtime, so nothing is published twice.

Manual fallback, if the watcher is off:

```
cd /c/Users/salma/FreeAgent/agent-sandbox/output/a50-songs
cp "<source>/<file>.mp3" "00 - <file>.mp3"
python build.py . . "Songs for You"
git add -A && git commit -m "Add <file>" && git push origin master
```

## Verified 2026-12-24

- Live play on the Christmas track by real click: `currentTime` advancing, duration 173 s, cover art 140 px loaded, progress bar filling.
- Live file serves `200`, `Content-Type: audio/mp3`, `Content-Length: 4004651`.
- Watcher drop tested twice end to end: added and published within 90 s, removed and unpublished within 90 s, working tree clean after each.
- Single-instance guard tested: second launch logs `already running` and exits.

## Two builder gotchas

- ffmpeg `drawtext` needs the font copied next to the build (`_font.ttf`). A `C:/Windows/...` path fails through the filter parser.
- The strapline default in `build.py` must stay a single-line expression. A multi-line ternary is a syntax error.
