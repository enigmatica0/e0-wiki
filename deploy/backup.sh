#!/bin/sh
# Daily: consistent SQLite snapshot + uploads, keep 14 days.
set -e
d=/srv/tc2-wiki/backups; mkdir -p "$d"; t=$(date +%F)
sqlite3 /srv/tc2-wiki/data/my_wiki.sqlite ".backup '$d/db-$t.sqlite'"
tar -czf "$d/images-$t.tgz" -C /srv/tc2-wiki images
find "$d" -type f -mtime +14 -delete
