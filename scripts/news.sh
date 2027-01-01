#!/usr/bin/env bash
# Collect news and store it as the only file on the "news" branch, so main keeps a clean history.
set -euo pipefail
work=$(mktemp -d)
if [ -n "$(git ls-remote --heads origin news)" ]; then
  git fetch --quiet --depth=1 origin news
  git show FETCH_HEAD:news.json > "$work/news.json"
  cp "$work/news.json" "$work/old.json"
fi
python3 "$(dirname "$0")/news.py" "$work/news.json"
if [ -f "$work/old.json" ] && cmp -s "$work/old.json" "$work/news.json"; then echo "Nothing new"; exit 0; fi
blob=$(git hash-object -w "$work/news.json")
tree=$(printf '100644 blob %s\tnews.json\n' "$blob" | git mktree)
commit=$(git -c user.name="news bot" -c user.email="actions@users.noreply.github.com" commit-tree "$tree" -m "Update player news")
git push --quiet --force origin "$commit:refs/heads/news"
echo "Saved"
