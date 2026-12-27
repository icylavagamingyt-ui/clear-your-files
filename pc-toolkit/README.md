# PC Toolkit

A small Windows tool that finds duplicate files, old temporary files, large files and empty folders, and shows storage use by folder and file type. It can also rename files in bulk.

## Run
Install Python 3.9 or newer from python.org, then run `python main.py`. No other packages are needed.

## Safety
- You review every scan and confirm before anything is removed.
- Duplicates are matched by SHA-256, rechecked before removal, and sent to the Recycle Bin.
- Temp files older than 24 hours are deleted **permanently**.
- System folders, AppData and links are skipped.

Test on a folder of copies first. Use at your own risk.

## Planned
startup manager.

## Test
`python -m unittest discover -s tests -t .`
