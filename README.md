# bookstack-to-markdown

One-shot exporter to convert a BookStack instance into an Obsidian-ready folder tree of Markdown files, while downloading images locally and rewriting links.

## Usage

install
```bash
pip install git+https://github.com/Firlej/bookstack-to-markdown.git
```

use
```bash
bookstack-to-markdown \
  --base_url "https://bookstack.example.com" \
  --token_id "TOKEN_ID" \
  --token_secret "TOKEN_SECRET" \
  --output_dir ~/bookstack
```

remove package
```bash
pip uninstall bookstack-to-markdown
```
