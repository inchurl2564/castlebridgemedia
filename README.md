# Castle Bridge Media website

The Castle Bridge Media website: publishing, podcasts and data. Originally rebuilt from the Wix site. It is plain HTML and CSS with no
server or framework, so it can be hosted on GitHub Pages, Netlify, Cloudflare Pages or any web host.

Pages use clean addresses (`/publishing/`, `/books/<title>/`, `/podcasts/`); the old Wix addresses
(`/catalog`, `/product-page/<slug>`, `/podcast-1`) permanently redirect via `_redirects`, so
existing links to books keep working after you point the domain here.

## Editing content

All content lives in `data/`:

| File | What it holds |
| --- | --- |
| `data/books.json` | Every title: name, ribbon ("On Sale Now!"), cover path, description (HTML), store links |
| `data/authors.json` | Author names, photos and bios (shown alphabetically by surname) |
| `data/site.json` | Home-page featured titles, catalog order, Castling Books titles, press links on About |
| `data/projects.json` | Data sites shown on /data and the home page: `name`, `url`, `description`, optional `image` |
| `data/podcast.json` | Latest podcast episodes, refreshed from the Spreaker RSS feed on every build |

Images are in `images/covers/` and `images/authors/`. Brand copy (tagline, the Publishing / Podcasts / Data descriptions, "What guides us") is at the top of
the page section in `build.py`, along with page text for Submissions and About. Styles are in
`css/style.css`; the menu, catalog filters and author "Read more" are in `js/site.js`.

After editing, regenerate the HTML:

```bash
python3 build.py
```

Preview locally:

```bash
python3 -m http.server 8000
```

then open http://localhost:8000.

## Differences from the Wix site

- **No shop checkout.** Wix sold e-book downloads directly. Each book page now has a
  "Buy on Amazon" button using the Amazon link from that book's description. Prices are kept in
  `data/books.json` but not shown.
- **Mailing-list signup** was a Wix form; it's not included. Add a form from a service such as
  Buttondown or Mailchimp to the footer in `build.py` if you want it back.
- **Contact form** is replaced by a mailto link to castlebridgemedia@gmail.com.
- **Podcast page** lists the latest episodes from the Spreaker feed; a daily GitHub Action keeps it current.
- **New Data section** (`/data/`) for data sites.
- **Catalog search** was added.

## Hosting

The site is hosted on **Cloudflare Pages** (project `castlebridgemedia`) at
https://castlebridgemedia.com, with https://castlebridgemedia.pages.dev as Cloudflare's own address.
Cloudflare deploys automatically on every push to `main`, including the daily podcast update.
There is no build step on Cloudflare: the HTML is built by `build.py` and committed.

The domain is registered at GoDaddy, with its nameservers pointing at Cloudflare.

## Phone hero image

On phones, the cover collage behind the home-page headline is a single pre-rendered image,
`images/hero-collage.jpg` (about 40 KB), so phones don't download 15 covers. Computers show the live
collage. If you change the featured books, regenerate it:

```bash
python3 build.py && python3 -m http.server 8765 &
node tools/snapshot-collage.js
```

then convert `images/hero-collage.png` to JPEG (or ask Claude to).

## Search engines and sharing

`build.py` also writes `sitemap.xml`, `robots.txt` and `_headers` (Cloudflare: keeps the `pages.dev`
addresses out of search results and sets image/CSS caching). Every page has a canonical URL on
castlebridgemedia.com; book pages and the podcast page include schema.org structured data
(Book, PodcastSeries, Organization).

Lists use smaller copies of covers and author photos from `images/*/thumbs/`. After adding a cover
or photo, run `python3 tools/make-thumbnails.py` (needs Pillow); until then the full image is used.
