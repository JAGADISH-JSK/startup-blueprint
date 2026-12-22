import asyncio
import io
import html
import json
import logging
import re
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request, UploadFile, Query
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import engine
import storage
from planning import Assumptions, enrich, forecasts, milestones, allocation, assessment

WEB = Path(__file__).resolve().parent / "web"
lock = asyncio.Lock()


@asynccontextmanager
async def startup(app):
    storage.init()
    yield


app = FastAPI(lifespan=startup, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def local_access(request: Request, call_next):
    if request.method not in ("GET", "HEAD"):
        size = request.headers.get("content-length", "0")
        if not size.isdecimal() or len(size) > 10 or int(size) > 5_100_000:
            return JSONResponse({"detail":"Request too large."}, status_code=413)
        if request.headers.get("X-Blueprint") != "local":
            return JSONResponse({"detail":"Open the app locally."}, status_code=403)
        if request.headers.get("origin", str(request.base_url).rstrip("/")) != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail":"Invalid origin."}, status_code=403)
    res = await call_next(request)
    res.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    res.headers["Cache-Control"] = "no-store"
    res.headers["Referrer-Policy"] = "no-referrer"
    return res


class Brief(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    idea: str = Field(min_length=12, max_length=800)
    location: str = Field(min_length=2, max_length=70)
    mode: Literal["Full","Quick"] = "Full"
    industry: Literal["Auto", "Software", "Food", "Hardware", "Retail", "Education", "Agriculture", "Healthcare", "Services"] = "Auto"
    customer: str = Field(default="", max_length=120)
    team: str = Field(default="", max_length=160)
    price: int | None = Field(default=None, ge=1, le=10**8)
    units: int | None = Field(default=None, ge=1, le=10**6)
    unit: str = Field(default="", max_length=45)
    budget: int = Field(strict=True, ge=1000, le=1000000000)
    stage: Literal["Idea", "Prototype", "Launched"]


@app.get("/")
def home():
    return FileResponse(WEB / "index.html")


@app.get("/api/status")
async def health():
    return {"status":await engine.status(), "model":engine.MODEL, "busy":lock.locked(),
            "semantic":storage.semantic.available()}


@app.get("/api/library")
def library():
    return storage.library()


@app.post("/api/library")
def upload(file: UploadFile):
    name = (file.filename or "").replace("\\","/").split("/")[-1][:120]
    raw = file.file.read(5_000_001)
    if len(raw) > 5_000_000:
        raise HTTPException(413, "Choose a file smaller than 5 MB.")
    try:
        if name.lower().endswith(".pdf"):
            from pypdf import PdfReader
            pdf = PdfReader(io.BytesIO(raw))
            if pdf.is_encrypted or len(pdf.pages) > 75:
                raise ValueError()
            pages, size = [], 0
            for page in pdf.pages:
                text = page.extract_text() or ""
                size += len(text)
                if size > 1_000_000:
                    raise ValueError()
                pages.append(text)
        elif name.lower().endswith((".txt", ".md")):
            pages = [raw.decode("utf-8-sig")]
        else:
            raise ValueError()
    except Exception:
        raise HTTPException(422, "Use an unlocked text PDF up to 75 pages, or UTF-8 TXT or Markdown.")
    try:
        return {"chunks": storage.add_notes(uuid.uuid4().hex, name, pages)}
    except ValueError as exc:
        raise HTTPException(422, str(exc))


class ResearchQuery(BaseModel):
    term: str = Field(min_length=3, max_length=100)


@app.post("/api/research")
async def research(query: ResearchQuery):
    """Search only a user-entered public topic. No plan or local text is sent."""
    try:
        async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
            response = await client.get("https://en.wikipedia.org/w/api.php",
                params=dict(action="query", list="search", srsearch=query.term, srlimit=4, format="json"),
                headers={"User-Agent":"BlueprintStudy/1.0 (local startup research tool)"})
            response.raise_for_status()
            return [{"title":r["title"][:100], "pageid":int(r["pageid"]),
                     "body":html.unescape(re.sub("<[^>]*>", "", r["snippet"]))[:600]}
                    for r in response.json()["query"]["search"]]
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, "Wikipedia declined this request. Open a source yourself and add a note below.") from exc
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(502, "Wikipedia search unavailable. Check your connection or use local documents.") from exc


class ReferenceNote(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=110)
    url: str = Field(max_length=500, pattern=r"^https://[a-zA-Z0-9./_?#=&%+-]+$")
    body: str = Field(min_length=15, max_length=4000)


@app.post("/api/research/note")
def save_note(note: ReferenceNote):
    try:
        return {"chunks":storage.add_notes(uuid.uuid4().hex, note.title, [note.body], note.url)}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


class ResearchNote(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    pageid: int = Field(gt=0)
    body: str = Field(min_length=15, max_length=600)


@app.post("/api/research/save")
def save_research(note: ResearchNote):
    title = "Wikipedia · " + note.title + " · " + datetime.now(timezone.utc).date().isoformat()
    url = f"https://en.wikipedia.org/?curid={note.pageid}"
    try:
        return {"chunks":storage.add_notes(uuid.uuid4().hex, title, [note.body], url)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.delete("/api/library/{identifier}")
def delete_document(identifier: str):
    return {"deleted": bool(storage.remove(identifier, document=True))}


@app.get("/api/plans")
def list_plans(q: str = "", stage: str = "", offset: int = Query(0, ge=0),
               limit: int = Query(50, ge=1, le=100)):
    return storage.history(q, stage, offset, limit)


@app.get("/api/plans/{identifier}")
def get_plan(identifier: str):
    return enrich(storage.read_plan(identifier)) or missing()


def missing():
    raise HTTPException(404, "This blueprint could not be found.")


@app.delete("/api/plans/{identifier}")
def delete_plan(identifier: str):
    return {"deleted":bool(storage.remove(identifier))}


def line(event):
    return json.dumps(event,ensure_ascii=False) + "\n"


@app.post("/api/generate")
async def create(brief: Brief):
    if lock.locked():
        raise HTTPException(409, "Another blueprint is in progress. Wait for it to finish.")
    await lock.acquire()

    async def stream():
        try:
            data = brief.model_dump(exclude_defaults=True)
            async for event in engine.generate(data):
                if event["step"] == "complete":
                    event.update(input=data,id=uuid.uuid4().hex,created=datetime.now(timezone.utc).isoformat())
                    await asyncio.to_thread(storage.save, event)
                yield line(event)
        except httpx.ConnectError:
            yield line({"error":"Ollama is offline. Restart the app with Start.cmd."})
        except httpx.HTTPError:
            yield line({"error":"Ollama could not finish. Close memory-heavy apps, then retry."})
        except ValueError as err:
            yield line({"error":str(err)})
        except Exception:
            logging.exception("Blueprint generation failed")
            yield line({"error":"Generation failed. Check the local console and try again."})
        finally:
            lock.release()
    return StreamingResponse(stream(), media_type="application/x-ndjson")


class Revision(BaseModel):
    title: str = Field(default="", max_length=160)
    changes: dict[str, str] = Field(default_factory=dict, max_length=28)
    assumptions: Assumptions | None = None


def snapshot(plan, parent=None):
    plan.update(id=uuid.uuid4().hex, created=datetime.now(timezone.utc).isoformat(), parent=parent)
    storage.save(plan)
    return {"id": plan["id"]}


@app.post("/api/plans/{identifier}/forecast")
def calculate(identifier: str, assumptions: Assumptions):
    original = storage.read_plan(identifier) or missing()
    financials = forecasts(original["input"]["budget"], assumptions)
    return {"finance": financials, "assessment": assessment(original, financials)}


@app.post("/api/plans/{identifier}/versions")
def version(identifier: str, revision: Revision):
    original = storage.read_plan(identifier) or missing()
    for key, value in revision.changes.items():
        if key == "title" and len(value.strip()) > 160:
            raise HTTPException(422, "Keep the title under 161 characters.")
        if key not in engine.WRITTEN or not value.strip() or len(value)>1600:
            raise HTTPException(422, "Each editable passage needs 1 to 1,600 characters.")
        original["strategy"][key] = value.strip()
        if key == "customers" and "customer" in original["input"]:
            original["input"].pop("customer")
    if revision.title.strip():
        original["strategy"]["title"] = revision.title.strip()
    if "title" in revision.changes or revision.title.strip():
        original["strategy"]["outreach"] = engine.outreach(original["strategy"]["title"], original["input"]["location"])
    if revision.assumptions:
        a = revision.assumptions
        original["assumptions"] = a.model_dump()
        original["strategy"].update(milestones(a))
        original["input"].update(price=a.price, unit=a.unit, units=a.units)
    original["edited"] = sorted(set(original.get("edited",[])) | set(revision.changes) |
                                ({"title"} if revision.title.strip() else set()))
    return snapshot(original, identifier)


class AssistantTask(BaseModel):
    task: Literal["chat", "rewrite", "translate"]
    field: str = Field(default="", max_length=30)
    question: str = Field(default="", max_length=500)
    history: list[str] = Field(default_factory=list, max_length=4)
    language: Literal["English","Hindi","Telugu","Tamil","Kannada"] = "English"


@app.post("/api/plans/{identifier}/assistant")
async def assistant(identifier: str, task: AssistantTask):
    plan = await asyncio.to_thread(get_plan, identifier)
    if task.task == "chat" and not task.question.strip():
        raise HTTPException(422, "Enter a question.")
    if task.task == "chat" and task.language=="English" and re.search(r"\bbreak[ -]?even\b",task.question,re.I) and not re.search(r"\d",task.question):
        f, a = plan["finance"], plan["assumptions"]
        explanation = (f"At ₹{a['price']:,} per {a['unit']} and ₹{a['variable']:,} variable cost, "
                       f"each sale contributes ₹{f['margin']:,}. ")
        return {"answer": explanation + ("Break-even is unreachable. Raise the price or cut variable costs first."
                if f["breakeven"] is None else
                f"Covering ₹{a['fixed']:,} monthly fixed costs takes {f['breakeven']:,} units per month. Setup is excluded.")}
    if lock.locked():
        raise HTTPException(409, "Granite is busy. Try again shortly.")
    async with lock:
        try:
            answer = await engine.respond(plan, task.task, task.language, task.question, task.field,
                                          [v[:300] for v in task.history])
            return {"answer":answer}
        except (ValueError, httpx.HTTPError) as error:
            raise HTTPException(502, "Granite could not finish the request. Check model status and retry.") from error


class SavedSource(BaseModel):
    category: str = Field(max_length=50)
    title: str = Field(max_length=200)
    url: str = Field(default="", max_length=500, pattern=r"^(https://[a-zA-Z0-9./_?#=&%+-]+)?$")
    body: str = Field(max_length=4000)
    page: str | None = Field(default=None, max_length=60)
    checked: str | None = Field(default=None, max_length=30)
    method: str | None = Field(default=None, max_length=50)


class Backup(BaseModel):
    input: Brief
    strategy: dict[str,str] = Field(max_length=32)
    sources: list[SavedSource] = Field(max_length=25)
    assumptions: Assumptions | None = None


@app.post("/api/restore")
def restore(backup: Backup):
    if (not engine.FIELDS.keys() <= backup.strategy.keys()
            or not backup.strategy.keys() <= engine.FIELDS.keys() | engine.WRITTEN.keys()
            or not all(v.strip() and len(v)<=2000 for v in backup.strategy.values())
            or not any(r.category=="Market" for r in backup.sources)):
        raise HTTPException(422, "This file is missing required report content.")
    data = backup.input.model_dump(exclude_defaults=True)
    plan = dict(input=data, strategy=backup.strategy, sources=[r.model_dump() for r in backup.sources],
                budget=allocation(data["budget"],data["idea"],data["stage"],data.get("industry")),
                metrics={}, imported=True, step="complete")
    if backup.assumptions:
        plan["assumptions"] = backup.assumptions.model_dump()
    return snapshot(plan)


app.mount("/static", StaticFiles(directory=WEB), name="static")
