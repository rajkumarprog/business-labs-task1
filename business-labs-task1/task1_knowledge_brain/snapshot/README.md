# Snapshot data (18 articles)

`snapshot_articles.json` is a small starter set so the chat works the first time you run it, before any crawl.

How it was made, honestly:
- The 18 article URLs, titles, folders and `lastmod` dates are real, from the live sitemap on 14 Dec 2026.
- The machine this was built on could not reach the help-center site directly, so the crawler could not be run there.
  The article text was read with a web-reading tool and written down **in shorter, paraphrased form**, not word for word.
- Screenshot URLs are the real image addresses. Where the help center gives no alt text, `context` holds a short
  note on which step the screenshot shows.

Once you run `python run.py crawl`, real full-text articles replace this snapshot (same ids, so nothing is duplicated).
