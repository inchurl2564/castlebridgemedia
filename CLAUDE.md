# Castle Bridge Media website

Static site for https://castlebridgemedia.com, hosted on Cloudflare Pages from the `main` branch.
**Read `HANDOFF.md` first** for the full history, decisions, rules and open to-dos.

## Working rules
- Edit `data/*.json` (and `build.py` / `css/` / `js/` for layout), never the built HTML by hand.
- Rebuild with `python3 build.py`; after adding covers or author photos also run
  `python3 tools/make-thumbnails.py`. Commit source and build output together.
- Pull/rebase before pushing: a daily GitHub Action also commits podcast updates to `main`.
- Pushing to `main` publishes within about a minute. When the owner asks to see a change first,
  put it on a separate branch and send screenshots; only merge to `main` when they say publish.
- After publishing, confirm the change on the live site.
- Commit as `inchurl2564 <inchurl2564@users.noreply.github.com>`.
- Description formatting (quotes, titles, headings, dashes, praise sections) is applied by
  build.py; follow the rules in HANDOFF.md section 6 rather than hand-formatting.
- Old Wix URLs must keep redirecting (build.py writes `_redirects`).
- Don't edit reviewer quotes beyond obvious typos; contributors per the owner's word.
