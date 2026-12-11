# Castle Bridge Media website: handoff

Last updated: November 30, 2026. This is the full record of how castlebridgemedia.com was rebuilt:
what was done, the decisions and the reasons for them, what went wrong and how it was fixed, the
rules now in place, and what is still open. Standing rules for future work are also in `CLAUDE.md`.

---

## 1. Where things stand

- **Live site:** https://castlebridgemedia.com (www redirects there too), hosted on **Cloudflare Pages**,
  project `castlebridgemedia`, deploying automatically from the `main` branch of
  `github.com/inchurl2564/castlebridgemedia` within about a minute of every push. Cloudflare's own
  address, https://castlebridgemedia.pages.dev, is kept out of search results.
- **Content:** 63 books, 104 authors, 62 press links, 1 data site (The Rallyback), and 1,049 podcast
  episodes (Castle of Horror Podcast, 2011 to now).
- **Domain:** registered at **GoDaddy**; nameservers point to **Cloudflare**, which manages all DNS.
- **Email:** Microsoft 365 for @castlebridgemedia.com addresses (bought through GoDaddy, with
  Proofpoint filtering). The public contact address on the site is castlebridgemedia@gmail.com.
- **Old hosts:** the Wix site is still running but nothing points to it (cancel when ready, see To-dos).
  The temporary GitHub Pages copy was unpublished on December 2, 2026 (inchurl2564.github.io/castlebridgemedia now 404s).

## 2. How the site works

Plain static HTML; no server, framework or Cloudflare build step. `python3 build.py` (standard
library only) reads the data files and writes every page, then the built HTML is committed.

| Path | What it is |
|---|---|
| `build.py` | The generator: page layout, all page templates, brand copy, description formatting rules, podcast feed reader, sitemap/robots/_headers/_redirects writer |
| `data/books.json` | Every book: name, ribbon, cover, `description_html` (original text, lightly edited), Amazon links, `genres`, anthology `contributors` |
| `data/authors.json` | Author names, photos, bios, in alphabetical order by last name |
| `data/site.json` | Featured titles, catalog order, Castling Books titles, press list for About |
| `data/projects.json` | Data sites shown on /data/ and the home page (currently The Rallyback) |
| `data/podcast.json`, `data/podcast_archive.json` | Latest episodes (from the RSS feed) and the older episodes the feed no longer carries (from Spreaker's public API) |
| `css/style.css`, `js/site.js` | All styling; small scripts (catalog search/genre filter, podcast archive search, author "Read more", contact form, back-to-top, phone sample links) |
| `images/` | Covers, author photos, `thumbs/` (smaller copies for lists), logo and icons, `hero-collage.jpg`, `og-image.png` |
| `tools/make-thumbnails.py` | Regenerates `images/*/thumbs/` after adding covers or photos (needs Pillow) |
| `tools/snapshot-collage.js` | Regenerates the phone hero collage image (needs Playwright) |
| `.github/workflows/update-podcast.yml` | Rebuilds daily at 11:17 UTC and commits if new podcast episodes appeared |

**Page addresses:** `/`, `/publishing/`, `/books/<title-slug>/`, `/castling-books/`, `/authors/`,
`/submissions/`, `/podcasts/`, `/data/`, `/about/`. Old Wix addresses (`/catalog`,
`/product-page/<wix-slug>`, `/podcast-1`) permanently redirect via `_redirects`, which build.py writes.

## 3. Timeline: what we did

1. **Scraped the old Wix site** (owner's own site): all text, 63 books with covers and descriptions,
   100 author bios and photos, press links, submissions info. Wix renders with JavaScript, so pages
   were read with a headless browser and the store data parsed from the page source.
2. **First rebuild** as a static site in the new GitHub repo, published on GitHub Pages.
3. **Podcast:** episodes pulled from the Spreaker RSS feed with players and artwork; daily auto-update.
4. **Rebrand** to "Stories, data and the people who love them," with three pillars (Publishing,
   Podcasts, Data) and "What guides us." Added the Data section with The Rallyback.
5. **Redesign for personality:** Gloock / Source Serif 4 / IBM Plex Mono type; paper, ink, blood-red
   and pulp-yellow palette; castle battlement edges; printed hard-shadow buttons; cover-wall hero;
   stats strip; "On the air" bar; home page told in three chapters.
6. **Many refinements** (menus, sizes, widths, phone layout, collage, logo, etc. See section 4.)
7. **Features:** genre filters, podcast archive search (all 1,049 episodes), anthology contributors
   linked to bios, Kindle "Read a sample", site-styled contact form, back-to-top arrow, SEO.
8. **Moved hosting to Cloudflare Pages** and the domain's DNS from GoDaddy to Cloudflare; fixed email
   authentication (SPF) along the way.
9. **Content clean-up:** proofread all 63 descriptions; consistent formatting of quotes, titles,
   headings, dashes and author lists; clean URLs.
10. **New logo** from the owner, plus favicons, home-screen icon and link-preview image.
11. **Added four missing contributor bios** (Sarah Stegall, Amanda DeWees, Emma E. Murray, Bryan Young).
12. **Bookshop.org affiliate buttons and a privacy page** (`/privacy/`, linked in the footer).

## 4. Decisions and why

**Design and layout**
- *Editorial look, then more personality.* The first redesign looked generic ("AI-made"); the fix
  used the brand's own materials (castle battlements, real book covers, genre-pulp colors) instead
  of stock patterns.
- *Menu: Publishing · Podcasts · Data · About.* Authors removed from the top menu (still reachable
  from the Publishing tabs, footer and book pages); "Books" renamed "Publishing."
- *Intro text capped at two-thirds width* on desktop (full width on phones) for readability.
- *Serif sizes reduced* about 10–15% (body) and 15% (headlines) because they felt too large.
- *Phone header:* centered logo and name, larger logo, a swipeable menu row instead of a Menu button.
- *Phone hero:* the faded cover collage behind the headline, served as **one 43 KB image**
  (`images/hero-collage.jpg`) instead of 15 covers (~4 MB). Tried solid black (owner disliked) and
  warm paper (published, then replaced by the snapshot approach). Desktop keeps the live collage.
- *Collage excludes the publishers' own titles* (In Churl Yo, Jason Henderson); the featured row
  further down is left unchanged on purpose.
- *Back-to-top arrow:* plain black circle, phones and desktop, appears after scrolling.
- *Phone podcast episodes:* stacked cards on the page background with separators (not black cards);
  descriptions stay shortened everywhere (owner chose consistency over full text on phones).
- *Publishing page header* compacted: text tabs, search plus a Genre dropdown on one line.
- *No "On Sale Now" stickers;* only "Pre-Order Now" (Kudzu) remains, because it tells readers
  something useful.
- *Stats strip numbers are real:* 63 books (catalog count), 100+ authors (author count; currently
  104), 1,049 episodes since 2011 (computed from Spreaker, not the feed's 1,000 limit).

**Copy (owner-approved wording)**
- Tagline: "Castle Bridge Media connects stories, data and the people who love them."
- Publishing: "We publish horror, mystery, fantasy and thriller fiction, plus nonfiction, for adults
  and young readers, with the close editorial attention only a small press can give." (one sentence,
  by request; earlier versions about "audiences" and "craft" were rejected)
- What guides us: "We're curious about why stories last. We champion our authors, give our guests
  room to talk, and show our sources. Everything we make is for readers, listeners and fans first."
  (rewritten because the original only fit the Data side)
- Home label: "An independent media company." "Who we are" was removed from About. The contact
  button says "Email us." Twitter was removed; Instagram and Threads added to the footer.

**Content**
- *Genres were assigned from each book's own description, not scraped from Amazon* (Amazon's terms
  forbid scraping; KDP categories aren't public). Stored in `books.json`; easy to edit.
- *Anthology contributors* came from the descriptions, were checked against the cover credits, then
  corrected by the owner (covers aren't complete: e.g., Jennifer Brody is in Vol. 9 though the cover
  omits her; the four names the cover check removed were restored). Futurepast is excluded.
- *R.L. Wilburn = Rich Wilburn* (byline linked to his bio).
- *Reviewer quotes all go at the bottom* under "Praise for *Title*" (before an About the Author
  section); "Advance Praise" was unified to "Praise for"; a repeated short excerpt was dropped.
- *Opening headlines* that only welcomed the reader or repeated the title were dropped; good
  taglines became an italic lead line. Section headings (series, About the Author, Praise) stay.
- *Titles of books, films, shows, games, magazines are italic* (not ALL CAPS), upright inside italic
  quotes; short-story titles keep quotation marks; series names stay plain.
- *Author lists in descriptions are alphabetical by last name* with a serial comma, spellings unified
  with the Authors page. Vol. 1, 2 and 12 are prose and were left as written.
- *First-person asides removed* from Vol. 1 ("that's me") and Vol. 2 ("our fearless editor").
- *Clean URLs* with permanent redirects from every Wix address, so no links break.

**Infrastructure**
- *Cloudflare Pages* instead of GitHub Pages: owner's choice; also gives `_headers`/`_redirects`.
- *Contact form is the site's own design* but submits into the owner's existing Google Form, so
  responses and email notifications work exactly as before.
- *SEO:* canonical URLs, sitemap, robots.txt, schema.org data (Book, PodcastSeries, Organization),
  thumbnails for faster pages, pages.dev hidden from search.
- *Cache-busting:* CSS, JS, logo and icon URLs carry a content fingerprint (`?v=…`) so browsers
  always load the latest version after a change.

## 5. Problems and how they were solved

| Problem | Cause | Fix |
|---|---|---|
| Live site looked like the old design | Browser cached the old stylesheet | Fingerprinted asset URLs |
| Redrawn logo "didn't look right" | Vector redraw of the castle didn't match | Restored the original; later replaced by the owner's new high-res logo |
| Old logo kept showing after restore | Same file name, cached | Fingerprinted logo/favicon URLs |
| Podcast count said 1,000 "since 2013" | RSS feed caps at 1,000 episodes | Build reads Spreaker's public API for older episodes; count/year computed |
| Back-to-top button floated high and jumped | CSS class `show` clashed with the podcast show card's class | Renamed to `is-visible`; lowered; no slide animation |
| Rallyback card too wide on small phones | Fixed 320 px minimum width | `min(320px, 100%)` |
| Podcast description too wide on phones | Long unbreakable URL | `overflow-wrap: anywhere` |
| Read a sample unreliable on phones | Amazon's web reader on mobile | Phones go to the Amazon book page; desktops keep the Kindle reader link |
| Contact form showed a Google sign-in | Form set to "Verified" email collection | Owner switched to "Responder input"; tested with two real submissions |
| Cloudflare "No active routes" | Project created as a **Worker**, not Pages | Deleted; recreated under Pages |
| "Disconnected from Git account" | GitHub app lost access after the Worker was deleted | Re-granted access at github.com/settings/installations |
| Error 1034 / ERR_SSL in Chrome | Stale DNS answers in Chrome during the 48-hour nameserver switch | Cleared Chrome's host cache; resolved on its own |
| SPF SOFTFAIL on outgoing email | Mail is sent through Proofpoint servers not listed in SPF | SPF now: `v=spf1 include:secureserver.net include:spf.protection.outlook.com a:dispatch-us.ppe-hosted.com ~all` (PASS confirmed) |
| Leftover "On Sale Now / Pick up your copy / BUY" text | Buy links embedded in Wix descriptions | Build strips call-to-buy links; buttons generated from the Amazon links |
| Merged/wrong press links on About | Original parser joined lines | Rebuilt the list from the old page: 62 items, one link each |
| Stray bold / unstyled quotes | Wix formatting; long or odd attributions | Quote detection handles long attributions, dash variants and publication names |
| Drop cap on a heading or quote | First element wasn't text | Drop cap only when a description opens with regular text |

**Things that were tried and reverted:** a vector redraw of the logo; a solid black, then solid
paper, phone hero; full podcast descriptions on phones; Amazon category scraping (not done).

## 6. Rules and procedures now in place

**Editing content**
- Change data in `data/*.json`, never the built HTML; then run `python3 build.py` and commit
  everything (data, build output, images) together. Cloudflare deploys `main` automatically.
- After adding covers or author photos, run `python3 tools/make-thumbnails.py`.
- After changing featured books, regenerate the phone collage (see README).
- New author: square-crop the photo (face centered, no white corners) to 500×500 at
  `images/authors/<slug>.jpg`, insert into `authors.json` in last-name order, add the slug to each
  anthology's `contributors`, run thumbnails and build. To link a web address in a bio, add
  `"links": [{"text": "<as written in the bio>", "url": "https://…"}]` to the author; the build turns that text into a
  link. Check the address works first; link only the author's own sites (not publications in their credits). Fix obvious grammar/spelling in bios and
  mention the changes; use curly quotes; shorten web addresses (e.g., `amandadewees.com`).
- Bookshop.org button: set `"isbn"` (the print edition's ISBN-13) on the book in `books.json`. The build then
  adds a white "Buy on Bookshop.org" button after the red Amazon button (affiliate ID 132364, `bookshop.org/a/132364/<isbn>`) and, at the end of the description, a one-line affiliate
  note linking to the privacy page. Books without an ISBN show no Bookshop button.
- About page "Leadership" section: edit `leadership` in `data/site.json` (name, role, photo, bio paragraphs;
  `*Title*` becomes an italic title). The first paragraph always shows; the rest sits behind a "+ Full bio" toggle.
- Covers and author photos are linked with a `?v=<content hash>` tag (build.py `thumb()`), so a replaced
  image shows at once even though `_headers` lets browsers cache images for a week. Keep the same file name.
- About page "In the press": `press` in `data/site.json`, newest first. Items with `"featured": true` show first
  (currently 12: NYT, NPR 1A, Economist, PW, Kirkus x2, Booklist, New Scientist, Deadline, Audies, BBC, KUT);
  the rest sit behind a "+ Show all" toggle. Both groups keep list order. Add new press at the top of the list.
- Privacy page text lives in build.py; change `PRIVACY_UPDATED` when the policy changes. If analytics,
  a newsletter or another affiliate program is added, update the policy too.
- New book: needs an Amazon link; it gets a `/books/<title>/` address, genres, sample link and
  formatting automatically.

**Description formatting (applied automatically by build.py)**
- Attributed quotes: italic, curly quotes, "— Name" on its own line, gathered under "Praise for *Title*".
- Titles italic via `<cite>`; ALL-CAPS titles in title case; short stories in quotation marks.
- Section headings consistent; opening welcome/title headlines dropped; taglines as italic lead lines;
  "About the Author" always a section heading.
- Em dashes closed (no spaces); paragraph per passage; no stray bold or Wix styling.

**Owner preferences**
- Show changes as a preview before they go live when the owner asks to see first (use a separate
  branch; GitHub Pages/Cloudflare publish only `main`).
- Prefer recommendations with a clear pick over long option lists; keep single sentences when asked.
- Don't edit reviewer quotes beyond obvious typos; flag anything substantive instead.
- Contributors: the owner's word overrides covers and descriptions.

**Publishing workflow**
- Commit as `inchurl2564`, push to `main`, then confirm the change is live on castlebridgemedia.com.
- The daily podcast job also commits to `main`; always pull/rebase before pushing.

## 7. Accounts and settings (no secrets here)

- **GitHub:** repo `inchurl2564/castlebridgemedia` (public on purpose: public repos use no Actions minutes from the owner's
  GitHub Pro plan, and the repo holds no secrets; GitHub Pages is off); Claude GitHub App installed with access to it;
  Cloudflare Workers and Pages app installed with access to it.
- **Cloudflare:** Pages project `castlebridgemedia` (production branch `main`, no build command,
  output `/`); custom domains castlebridgemedia.com and www; universal SSL certificate auto-renews.
- **DNS (Cloudflare):** apex and `www` CNAME → castlebridgemedia.pages.dev (proxied); MX → Outlook;
  SPF as above; `autodiscover` CNAME → autodiscover.outlook.com (DNS only); `email` CNAME → GoDaddy
  webmail (DNS only); Mailchimp DKIM (`k2`, `k3`) and `_dmarc` records.
- **Google Form** (contact): responses and email notifications in the owner's Google account.
- **Claude Code cloud environment** "castlebridgemedia": allows Spreaker, the old Wix hosts,
  therallyback.com, read.amazon.com, Google Fonts and Google Forms, so future sessions can rebuild
  and test.

## 8. To-dos and plans

- [ ] **Email:** send 2–3 more test emails to Gmail and confirm SPF stays PASS (Gmail → ⋮ → Show original).
- [ ] **Wix:** export anything worth keeping (form submissions, orders, contacts), then cancel the plan.
      Cancelling does not affect the GoDaddy domain or Microsoft 365 email.
- [ ] **Podcast update:** confirm "Update podcast episodes" shows green runs in GitHub → Actions.
- [ ] **Chrome:** recheck castlebridgemedia.com and www in Chrome (normal settings) and on a phone.
- [x] **Bookshop.org:** all 63 books have paperback ISBNs (Bowker list; Amazon-issued ISBNs for the older titles).
      *Highbinder* (Katharine Coldiron) is coming; don't add it yet.
- [ ] **Bio links (checked Dec 2, 2026):** 39 working addresses linked. miracleaustin.com was dead (Wix
      "domain not connected") and was removed from her bio. These didn't load when checked, so confirm in a browser: jessicaleeanderson.com,
      davidboop.com, amandadewees.com, willmcdermott.com, martinottwriter.com, generationsgeek.com; Facebook pages for
      David Boop, James A. Moore and Heath W. Shelby showed a login wall. Social handles are left as plain text.
- [ ] **Podcast Bookshop links (parked by owner, Dec 6, 2026):** add a white "Get the book on Bookshop.org" button
      to Castle Talk author episodes (380 Castle Talk episodes since 2017; ~112 are with authors). Fully automatic
      lookup was tested and doesn't work: Open Library found 2 of 11 recent books (new releases are missing), and
      Bookshop has no public search API (scraping it would raise the same terms issue as Amazon). Bookshop support also
      confirmed (Dec 2026) that a search-results link can't carry the affiliate ID: links must point to a specific book (ISBN). Options: (a) the
      owner puts the Bookshop affiliate link in the Spreaker show notes and the build turns it into a button
      (also shows in podcast apps); or (b) the owner sends Claude the Bookshop link/ISBN per episode and it goes in
      a data file. Backfill only the last ~10 author episodes.
- [ ] **Author bio:** photo and bio for **JP Brown** (*Castle of Horror* Vol. 6: *Femme Fatales*).
- [ ] **Search engines:** add castlebridgemedia.com to Google Search Console (Domain property,
      TXT record in Cloudflare) and submit `https://castlebridgemedia.com/sitemap.xml`; import into
      Bing Webmaster Tools.
- [ ] **Optional:** Cloudflare redirect rule www → castlebridgemedia.com ("Redirect from WWW to root").
- [ ] **Optional:** update links you control (Instagram bio, Linktree, Amazon/Goodreads author pages)
      to the new `/books/…` addresses (old ones still redirect).
- **Elsewhere:** The Rallyback YouTube video plan was moved to The Rallyback's own project.

**Bookshop.org decisions (owner):** Amazon stays the main (red) button; Bookshop.org follows in white (Bookshop-first in red was tried and reverted). Monster Kid Detective
Squad 1–3 use the newer 979-8 ISBNs (the 978-1 editions are out of print); *Yesterday's Tomorrows* links
the paperback only.
