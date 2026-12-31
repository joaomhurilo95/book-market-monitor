# Book Market Monitor

## Goal
Show, with a real case, how data from websites, APIs and PDF files becomes one checked report that a client can trust.

## Know before changing
- `app/book_monitor/settings.py` has every folder, address and limit.
- The website is made for scraping practice; invoices and video comments are fictional.

## Rules
- **Nothing fails silently:** what could not be collected goes to the failures list with a readable reason.
- **Collect responsibly:** one request at a time, with pauses, through `app/book_monitor/web_requests.py`. Official APIs only for YouTube, no login walls, and no site whose terms forbid it.
- **No real comments in the repository.** Samples in `input_data/samples/` are fictional; collected texts stay local (see `.gitignore`).
- A new supplier is a new entry in `SUPPLIER_LAYOUTS`, in `app/book_monitor/supplier_invoices.py`, plus a sample and a test.
- Tests never use the internet. Descriptive names, functions before classes.
- This repository is public: no personal data, keys or private notes in files or commit messages.

## Commands
| To | Run |
|---|---|
| run a quick demo (about 2 minutes) | `python app/run.py all --limit 40` |
| run one source | `python app/run.py prices`, `catalog`, `invoices`, `forum` or `comments` |
| run the tests, without internet | `python -m pytest` |

## Documents
| File | What it has |
|---|---|
| `README.md` | What the project is and has today. Written for visitors: plain language, results first. Update it when behaviour, commands or numbers change |
| `docs/media/` | Images and video of the README |
