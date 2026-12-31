# Book Market Monitor

**Collects data from websites, APIs and PDF files, checks it and delivers one Excel report.**

## What it is

An online bookstore wants to follow a competitor's prices, complete its own catalog, stop typing supplier invoices
by hand and know what readers are saying. The information is spread over web pages, public services, PDF files,
video comments and forums. This project brings them together, and says clearly what could not be read and why.

![Five sources, one report](docs/media/overview.png)

▶ **[Watch the video overview](docs/media/overview-video.mp4)** (1 min 34 s, narrated)

🧪 **[How to test it, in one image](docs/media/how-to-test.png)**

> Personal portfolio project. The price website is made for scraping practice, and the invoices and the video
> comments in this repository are fictional.

## What it has today

| Source | What is collected | Result in the demo |
|---|---|---|
| **Website (HTML)** | Title, category, price, stock and rating of every book | 1,000 books in 50 categories |
| **Public API** | Author and first publication year, matched by title | 165 of 200 matched, 13 marked for review |
| **PDF** | Items and totals of invoices in three different layouts | 12 of 13 invoices, 96 items |
| **YouTube API** | Public comments, cleaned and labelled by tone | 20 fictional comments |
| **Forum API** | Whole discussions, with every level of replies | 1,118 comments from 3 Hacker News discussions |

The client receives:
- **one Excel file**, with a summary first and one sheet per source;
- **the same tables in CSV**, and in a SQLite database;
- **a list of what was not collected**, with the reason for each item.

![The report](docs/media/report.png)

## How it works

### Why the numbers can be trusted

| Problem | What the project does |
|---|---|
| The website is slow or fails | Tries again, waiting longer each time. One failure does not stop the others. |
| The website changes its layout | Reports which field is missing, instead of saving an empty value. |
| Two sources have no common code | Matches by title, keeps a similarity score and marks doubtful cases for review. |
| An invoice does not add up | Recalculates every line and total, and marks the difference. One wrong invoice is planted in the demo, and it is caught. |
| A PDF is only a scanned picture | Lists it as not collected, with the reason: it needs text recognition (OCR). |
| The extraction rule needs a fix | The original pages are kept, so the data is extracted again without visiting the site. |

![Three invoice layouts, one table](docs/media/pdf.png)

### Collecting responsibly

- One request at a time, with a pause between them. Open Library's published limit is respected.
- YouTube is read only through its **official API**. Author names are discarded on arrival, and collected comments
  are deleted after 30 days, the next time comments are collected.
- Real comments are never stored in this repository. YouTube's policy accepts sentiment analysis only for approved
  uses, so the published demo uses fictional video comments.
- Reddit is not used: it blocks automated reading and only opens its API to approved projects. Hacker News, which has a
  public API, takes its place.
- The tone label measures the words, not the opinion about the book: praise for a dark story can score as negative.
- No login walls, and no collection from sites whose terms forbid it.

### How it is organized

```
app/run.py                 command line
app/book_monitor/
  book_prices.py           website: listing pages, then one page per book
  book_catalog.py          public API and matching by title
  supplier_invoices.py     PDF: one configuration per supplier layout
  video_comments.py        YouTube API, cleaning and tone
  forum_discussions.py     Hacker News API, tree of replies to rows
  web_requests.py          pauses, retries and readable errors
  storage.py               SQLite
  delivery.py              Excel and CSV files
input_data/samples/        fictional invoices and comments
output_data/               what the project delivers
app/scripts/               generator of the sample invoices
tests/                     27 tests, none of them uses the internet
```

A new supplier is a new entry in `SUPPLIER_LAYOUTS`, in `supplier_invoices.py`. No other code changes.

**Built with** Python, Requests, BeautifulSoup, pdfplumber, SQLite, openpyxl, VADER and pytest.

## How to use it

You need Python 3.11 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate              # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r app/requirements.txt
python app/run.py all --limit 40        # quick demo, about 2 minutes
```

The report is saved in `output_data/book-market-report.xlsx`, next to one CSV file per table. The repository already has
the [tables of a full collection](output_data), except the Excel file and the ones with texts written by people, which are
created when you run it.

| To | Run |
|---|---|
| collect all the books (about 20 minutes) | `python app/run.py prices` |
| match more books with Open Library | `python app/run.py catalog --limit 200` |
| read the invoices again | `python app/run.py invoices` |
| read the forum discussions again | `python app/run.py forum` |
| use the real YouTube API | copy `.env.example` to `.env`, add a free key and run `python app/run.py comments --live-comments` |
| run the tests | `python -m pytest` |

## Status

Finished. Published as a portfolio project.

### How this project was built

Scope, choice of sources and review by João Mhurilo; implementation pair-programmed with an AI assistant (Claude)
under that direction.
