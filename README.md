# bookstack-to-markdown

One-shot exporter to convert a BookStack instance into an Obsidian-ready folder tree of Markdown files, while downloading images locally and rewriting links.

## Setup

Create & activate a venv:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e .
```

## Run

```bash
bookstack-to-markdown \
  --base_url "https://bookstack.example.com" \
  --token_id "XXXX" \
  --token_secret "YYYY" \
  --output_dir ~/bookstack
```
Logs are printed to the console only.