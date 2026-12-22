"""SQLite evidence snapshots, full-text index and version history."""
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import semantic
from knowledge import SOURCES, CHECKED
from planning import sector

DB = Path(__file__).resolve().parent / "data" / "blueprints.sqlite3"


@contextmanager
def database():
    DB.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(DB, timeout=8)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def init():
    with database() as db:
        if db.execute("PRAGMA user_version").fetchone()[0] > 1:
            raise RuntimeError("This database requires a newer version of Blueprint.")
        db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE IF NOT EXISTS plans (
          id TEXT PRIMARY KEY, title TEXT, created TEXT, idea TEXT, plan TEXT);
        CREATE VIRTUAL TABLE IF NOT EXISTS notes USING fts5(
          category UNINDEXED, title, url UNINDEXED, keywords, body, doc UNINDEXED,
          tokenize='porter unicode61');
        CREATE INDEX IF NOT EXISTS plans_created ON plans(created DESC);
        PRAGMA user_version=1;
        DELETE FROM notes WHERE doc = 'base';
        """)
        db.executemany("INSERT INTO notes VALUES(?,?,?,?,?,'base')", SOURCES)


def add_notes(document_id, title, pages, url=""):
    rows = []
    for number, page in enumerate(pages, 1):
        words = page.replace("\x00", " ").split()
        for start in range(0, len(words), 90):
            text = " ".join(words[start:start+108])
            if len(rows) >= 900 or len(text) > 12000:
                raise ValueError("Use a shorter document with ordinary text.")
            if len(text) >= 15:
                rows.append(("Your research", title, url, f"page {number}", text, document_id))
            if start + 108 >= len(words):
                break
    if not rows:
        raise ValueError("No readable text found. Try a text-based PDF or TXT file.")
    with database() as db:
        db.executemany("INSERT INTO notes VALUES(?,?,?,?,?,?)", rows)
    return len(rows)


def library():
    with database() as db:
        docs = db.execute("""SELECT doc, title, count(*) chunks FROM notes
                           WHERE doc != 'base' GROUP BY doc ORDER BY max(rowid) DESC""")
        return {"documents": [dict(r) for r in docs], "sources": [
            dict(category=c, title=t, url=u, body=b, checked=CHECKED.get(t)) for c,t,u,k,b in SOURCES
        ]}


STOP = set(("the for and your our with using that from into app startup platform want this make "
            "people help helps india idea need create will build based service business online "
            "can new mobile local their software users customers city market via are who").split())


def retrieve(idea, location, industry="Auto"):
    kind = sector(idea, industry)
    def words(s):
        return re.findall(r"[^\W_]{3,}", s.casefold())
    excluded = STOP | set(words(location))
    terms = list(dict.fromkeys(t for t in words(idea) if t not in excluded))[:65]
    match = " OR ".join(f'"{t}"' for t in terms)
    with database() as db:
        base = [dict(r) for r in db.execute("""SELECT category,title,url,body FROM notes
                                              WHERE doc='base' ORDER BY rowid""")]
        hits = [] if not match else [dict(r) for r in db.execute("""SELECT rowid,category,title,url,
            substr(body,1,650) body,keywords AS page,doc FROM notes WHERE notes MATCH ?
            AND doc!='base' ORDER BY bm25(notes,0,1,0,0,3) LIMIT 48""", ("{title body} : (" + match + ")",))]
        candidates = hits[:24]
        if terms and semantic.available():
            ids = {row["rowid"] for row in candidates}
            candidates += [dict(r) for r in db.execute("""SELECT rowid,category,title,url,
                substr(body,1,650) body,keywords AS page,doc FROM notes WHERE doc!='base'
                ORDER BY rowid DESC LIMIT 24""") if r["rowid"] not in ids]
    hits, hybrid = semantic.rerank(terms, hits, candidates)
    local = []
    seen = []
    for row in hits:
        tokens = set(words(row["body"])) - excluded
        if any(len(tokens & old) / max(1, len(tokens | old)) > .65 for old in seen):
            continue
        if sum(r["doc"] == row["doc"] for r in local) >= 2:
            continue
        seen.append(tokens)
        row["method"] = "MiniLM + keywords" if hybrid else "Keywords"
        local.append(row)
        if len(local) == 3:
            break
    relevant = {
        "Plantix": kind == "Agriculture" and bool(re.search(r"\b(crop\w*|plantix|pests?|disease\w*)\b", idea, re.I)),
        "Swiggy": kind == "Food" and bool(re.search(r"\b(tiffin|lunch\w*|delivery|meals?|restaurants?|food)\b",idea,re.I)),
        "Zoho Inventory": bool(re.search(r"\b(inventory|warehouse|stock tracking)\b",idea,re.I)),
        "Shopify": kind == "Retail" and bool(re.search(r"\b(ecommerce|online|e-commerce)\b",idea,re.I)),
        "SWAYAM": kind == "Education",
        "Open Network for Digital Commerce": kind in ("Retail", "Food"),
        "Agriculture data catalogue": kind == "Agriculture",
        "Open Government Data India": kind != "Agriculture",
        "NIDHI PRAYAS 2.0": kind == "Hardware",
        "myScheme": kind != "Hardware",
        "FSSAI food licensing": kind == "Food",
        "Know Your Approvals": kind != "Food",
    }
    picks = [r for r in base if relevant.get(r["title"], True)]
    picks.sort(key=lambda r: r["category"] not in ("Market", "Competitors", "Channels"))
    for r in picks:
        r["checked"] = CHECKED.get(r["title"])
    for index, row in enumerate(local + picks, 1):
        row["ref"] = index
    return local + picks


def save(plan):
    with database() as db:
        db.execute("INSERT INTO plans VALUES(?,?,?,?,?)",
                   (plan["id"], plan["strategy"]["title"], plan["created"],
                    plan["input"]["idea"], json.dumps(plan, ensure_ascii=False)))


def history(q="", stage="", offset=0, limit=50):
    with database() as db:
        return [dict(r) for r in db.execute("""
            SELECT id,title,created,idea,json_extract(plan,'$.input.stage') stage,
              json_extract(plan,'$.input.location') location,json_extract(plan,'$.input.budget') budget,
              json_extract(plan,'$.parent') parent
            FROM plans WHERE instr(lower(title || ' ' || idea), lower(?)) > 0
            AND (?='' OR json_extract(plan,'$.input.stage')=?)
            ORDER BY created DESC LIMIT ? OFFSET ?""", (q, stage, stage, limit, offset))]


def read_plan(identifier):
    with database() as db:
        row = db.execute("SELECT plan FROM plans WHERE id=?", (identifier,)).fetchone()
        return json.loads(row[0]) if row else None


def remove(identifier, document=False):
    with database() as db:
        sql = "DELETE FROM notes WHERE doc=? AND doc!='base'" if document else "DELETE FROM plans WHERE id=?"
        if document:
            semantic.vector.cache_clear()
        return db.execute(sql, (identifier,)).rowcount
