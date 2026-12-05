#!/usr/bin/env python3
"""Upload files to the wiki as the bot (API action=upload), or delete them.

  WIKI_BOT_USER=SyncBot@sync WIKI_BOT_PASS=$(ssh rootvarnaparna cat /srv/e0-wiki/bot.pass) \
      python3 tools/upload.py [--comment TEXT] FILE[=WikiName.png] ...
  ... python3 tools/upload.py --delete WikiName.png ...

Without `=WikiName.png` the file keeps its own name. Existing files are overwritten (new
version). For files that should stay in sync with the repo, commit them to files/ instead:
tools/sync.py uploads them on its next run. Stdlib only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sync import Wiki  # noqa: E402  (reads WIKI_API, WIKI_BOT_USER, WIKI_BOT_PASS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--comment", default="upload.py")
    ap.add_argument("--delete", action="store_true", help="delete File:<name> instead of uploading")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    w = Wiki()
    w.login()
    for spec in a.files:
        if a.delete:
            w.delete(f"File:{spec}", a.comment)
            print("deleted", f"File:{spec}")
            continue
        path, _, name = spec.partition("=")
        name = name or Path(path).name
        w.upload(name, Path(path).read_bytes(), a.comment)
        print("uploaded", f"File:{name}")


if __name__ == "__main__":
    main()
