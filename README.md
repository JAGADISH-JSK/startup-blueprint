# Blueprint

An India-focused Startup Blueprint Generator for problem statement 20. The Windows workspace is configured for IBM Granite 4.0 Micro on Ollama. It uses no IBM Cloud services, credentials or hosted language models.

## Run on this laptop

1. Double-click **Start.cmd** or run `python run.py`. Keep the console open while using the app. If already running, Start opens the existing app.
2. Visit [the local planner](http://127.0.0.1:8765). The green indicator means the exact model tag is present.
3. Enter a customer, problem, proposed solution, Indian city or region, stage and a total 90-day budget in whole rupees. Or click a sample idea. Select **Generate blueprint**.
4. Leave the tab open. You can cancel a running request. Completed results appear under **My blueprints**. **Edit inputs** lets you generate another version. Print to PDF from a desktop browser or download Markdown.
5. Use **Stop.cmd** for a graceful shutdown, including a background instance. A running request may finish first. A separately managed Ollama server stays open.

## Working with a blueprint

- An unfinished brief is kept in this browser's local storage. **Clear form** removes it. A completed request clears the matching draft. The theme switch is also local. Keep a single drafting tab open to avoid overwriting another draft.
- Select **Full** for Granite analysis or **Quick** for six AI-written passages plus templates. Both share the same deterministic price, unit, sales goals and budget. Pick the industry manually if automatic classification misses the intended business. The optional fields also accept a customer description and team resources.
- Generation streams the budget and pilot preview first. A complete JSON response and Ollama's final stop signal are required before saving. There is one local model job at a time. CPU generation may take several minutes. The model unloads after 45 idle seconds. The app remains available.
- **Financials** lets you test assumptions and recalculate without saving. **Save scenario as version** copies the plan, updates price and goals throughout, and leaves the previous version intact. Export commands use the saved scenario. The allocation ring is a proposed spending ceiling. The cash-flow model uses your actual input assumptions independently.
- **Edit report** changes individual passages and can ask Granite to rewrite eligible passages. Calculated passages use the financial editor. The report preserves manual edits, which may introduce inconsistencies. Review them before sharing.
- **Ask Granite** uses the saved snapshot, recent conversation and a subset of retrieved material. Regular English questions about the saved break-even point use Python. The assistant can respond or translate individual passages in Hindi, Telugu, Tamil, Kannada or English. Language quality varies. Chat history clears when you leave the report.
- **My blueprints** supports search, stage filtering, pagination, comparisons, duplication and renaming as a new version. Deletion removes only the selected version. Legacy plans retain their saved content and receive illustrative calculator values on display. Add missing SWOT passages with the editor or regenerate from the inputs.
- Use **Print / Save PDF** for the expanded report, **Markdown** for text, or **Pitch deck** for a nine-slide standalone HTML file. Open the downloaded deck in a browser to print it in landscape. **Backup JSON** exports the saved plan and evidence. **Restore JSON** in the history view creates a separate imported copy. Use trusted files. These exports can include your research. They do not back up the entire document library.

## Calculations and evidence

The model proposes qualitative strategy and SWOT. Python calculates the financial tables and monthly goals. Defaults use an illustrative price by sector, 60% variable cost, 10% of available funds for monthly fixed costs and 20% for setup. Replace these with known figures. Startup costs are deducted once. Operating profit equals units times contribution less fixed costs. Positive contribution permits monthly break-even at fixed cost divided by contribution, rounded up. Sales goals are one, two and three times the first month's units. Scenario factors are 75%, 100% and 125%, rounded down to whole units. Runway extends the last month's burn. Cash is collected in the month of sale. The model excludes taxes, financing and delayed collections.

Readiness is the share of seven checks met. These cover a defined customer, team resources, matched research, a named benchmark, positive contribution, cash coverage and a non-negative operating result in month three. It measures preparation and assumptions. It cannot estimate the probability of success.

The local catalogue in `references.json` includes dated benchmark checks where available. General planning and funding notes are shown as background. Sector rules choose more specific notes. Only matched market, channel, benchmark and uploaded research excerpts go into the main generation prompt. References are retrieval snapshots. Always verify facts, eligibility, deadlines and estimates at the listed sources.

Upload trusted UTF-8 TXT, Markdown or text PDFs up to 5 MB and 75 pages. Scans need OCR. Extracted PDF text is capped at one million characters. Indexing uses up to 900 chunks of 108 words, overlapping by 18. SQLite FTS5 ranks matches, excludes location-only keywords, suppresses overlapping excerpts and limits each document to two of three returned passages. An optional offline encoder reranks up to 24 keyword results plus 24 recent excerpts. Consequently a semantic match in older material may be missed. A small in-memory vector cache reduces repeated work. First use may take longer and consume additional memory.

**Add a source note** saves your own summary and HTTPS link without fetching the website. **Search Wikipedia** is optional. Only the public topic you type there is sent to the English Wikipedia search API. You choose whether to save an excerpt. If search is blocked, open the source in your browser and add a note manually. See the [MediaWiki search API](https://www.mediawiki.org/wiki/API:Search).

## Privacy and limitations

The app listens on loopback. Generating, editing, uploading, searching local sources, chatting and viewing history work offline after setup. Optional Wikipedia searches and opening links use the internet. There is no automatic outreach. Generated suggestions, competitor hypotheses and translations need human review.

Local plans and extracted document text are stored in `data/blueprints.sqlite3`. There is no login or database encryption. Use a trusted computer. Removing a document excludes it from future searches. Existing reports retain their evidence until individually deleted. The original uploaded file is not stored. Keep personal data, credentials, logs and local model files out of source control. If keeping a full database backup, stop the app before copying it.

## Setup on a different machine

Install Python 3.11 or later with SQLite FTS5 and [Ollama](https://ollama.com/download/windows). In PowerShell in the project directory run

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull granite4:micro
.\Start.cmd
~~~

The default installation uses Ollama on port 11434. The prepared Windows workspace instead has an app-specific CPU runtime in `.runtime/portable` and verified model blobs in `.runtime/models` on port 11439. No change to the global PATH is needed. The local model is a quantized 3.4B model. See the [model card](https://ollama.com/library/granite4:micro) and [IBM Windows guide](https://www.ibm.com/granite/docs/run/granite-with-ollama-windows). The portable runtime is from [Ollama for Windows](https://github.com/ollama/ollama/releases/tag/v0.40.24). For redistribution, use the source project and install the runtime and model separately under their respective licenses.

If the status indicator reports a problem, check `.runtime/ollama.log`, close other memory-heavy applications and restart with Stop then Start. For an independently installed Ollama, use `ollama list` to confirm the exact model tag. The app-specific model is separate from a system Ollama installation.

## Optional semantic matching

This laptop already has a compatible cached model. On another machine, install the optional dependencies into the Python environment used by Start.cmd. The following setup downloads the model once. Runtime search only loads cached weights.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-semantic.txt
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('sentence-transformers/all-MiniLM-L12-v2',allow_patterns=['*.json','model.safetensors','vocab.txt'])"
~~~

The encoder looks in the default user Hugging Face cache. Set `BLUEPRINT_SEMANTIC=0` to use only keywords. If the encoder or optional packages are missing the planner falls back automatically. The bundled runtime and model are excluded from source control. Check model licensing before redistribution.

## Testing

Run `python -B -m unittest -v` for the isolated offline suite. It mocks model streams, online search and neural matching. Test the actual local model separately with a sample brief. For JavaScript syntax, use `node --check` on each file in `web`.
