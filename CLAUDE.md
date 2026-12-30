# Book Market Monitor

Collects data from a website, public APIs and PDF files, checks it and delivers one Excel report. Read `README.md` for the scope, the commands and the module map.

## Commands
| To | Run |
|---|---|
| run a quick demo (about 2 minutes) | `python run.py all --limit 40` |
| run one source | `python run.py prices`, `catalog`, `invoices`, `forum` or `comments` |
| run the tests, without internet | `python -m pytest` |

## Rules
- **Nothing fails silently:** what could not be collected goes to the failures list with a readable reason.
- **Collect responsibly:** one request at a time, with pauses, through `book_monitor/web_requests.py`. Official APIs only for YouTube, no login walls, and no site whose terms forbid it.
- **No real comments in the repository.** Samples in `data/samples/` are fictional; collected texts stay local (see `.gitignore`).
- A new supplier is a new entry in `SUPPLIER_LAYOUTS`, in `book_monitor/supplier_invoices.py`, plus a sample and a test.
- Tests never use the internet. Descriptive names, functions before classes.

## Documentation
- `README.md` is for visitors: plain language, results first. Update it when behaviour, commands or numbers change.
- `CHANGELOG.md` records what changed for whoever uses the project.
- Working notes stay in `_trabalho/`, which is not versioned.
- This repository is public: no personal data, keys or private notes in files or commit messages.
