# PC Toolkit: Cleaner

A small Windows tool that finds duplicate files and old temporary files.

## Run
Install Python 3.9 or newer from python.org, then run `python main.py`. No other packages are needed.

## Safety
- You review every scan and confirm before anything is removed.
- Duplicates are matched by SHA-256, rechecked before removal, and sent to the Recycle Bin.
- Temp files older than 24 hours are deleted **permanently**.
- System folders, AppData and links are skipped.

Test on a folder of copies first. Use at your own risk.

## Planned
Storage visualizer, bulk renamer, startup manager, large file finder.

## Test
`python -m unittest discover -s tests -t .`
