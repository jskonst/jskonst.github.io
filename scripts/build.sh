#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
HUGO="${HUGO:-hugo}"
"$HUGO" --destination public --cleanDestinationDir
# Keep the original Octopress tree available for comparison. Only these
# known asset directories are copied, not other Pages projects or sources.
for path in assets images javascripts stylesheets; do
  cp -R "$path" public/
done
cp CNAME favicon.png public/
# Keep opaque Atom IDs stable for existing readers. Upgrade navigation and
# historical media links rather than rewriting the feed identity.
python3 - <<'PY'
from pathlib import Path
src = Path("atom.xml").read_text(encoding="utf-8")
src = src.replace('href="http://jskonst.ru/', 'href="https://jskonst.ru/')
src = src.replace('http://img-fotki.yandex.ru/', 'https://img-fotki.yandex.ru/')
Path("public/atom.xml").write_text(src, encoding="utf-8")
PY
