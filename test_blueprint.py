"""Run offline with python -m unittest -v. Tests use a temporary database."""
import json
import httpx
from planning import defaults, milestones, Assumptions, forecasts
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
import engine
import storage

BRIEF = dict(idea="Identify crop diseases with phone photos for farmers.",
             budget=203413, location="Hyderabad", stage="Idea")


class BlueprintTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("semantic.MODEL", None))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        original = storage.DB
        self.addCleanup(setattr, storage, "DB", original)
        storage.DB = Path(tmp.name) / "db.sqlite"
        self.client = self.enterContext(TestClient(app.app,base_url="http://127.0.0.1:8765",
                                                   headers={"X-Blueprint":"local"}))

    def test_retrieval(self):
        def titles(idea):
            return [r["title"] for r in storage.retrieve(idea, "India")]
        lunch = titles("lunch for university students delivered by bicycle")
        self.assertIn("FSSAI food licensing", lunch)
        self.assertNotIn("SWAYAM", lunch)
        self.assertIn("SWAYAM", titles("Online coaching for graduates"))
        self.assertIn("Plantix", titles(BRIEF["idea"]))
        self.assertIn("NIDHI PRAYAS 2.0",titles("solar sensor hardware"))
        self.assertNotIn("FSSAI food licensing",titles("cloud software for home offices"))
        self.assertNotIn("Plantix",titles("detect skin disease from a photo"))

    def test_budget(self):
        for sector in ("tiffin", "sensor", "retail", "software"):
            for amount in (1000, 1001, 152341, 10**9):
                self.assertEqual(sum(engine.allocation(amount, sector, "Idea")["items"].values()),amount)

    def test_uploaded_data_reaches_prompt(self):
        c = self.client
        result = c.post("/api/library",files={"file":("research.txt", b"Crop disease interview project Ravenfern in Telangana.")})
        self.assertEqual(result.json()["chunks"], 1)
        refs = storage.retrieve(BRIEF["idea"],BRIEF["location"])
        self.assertIn("Ravenfern",engine.prompt(BRIEF,refs)[1]["content"])
        self.assertNotIn("Ravenfern",str(storage.retrieve("ecommerce shopping sites","Pune")))
        doc = c.get("/api/library").json()["documents"][0]
        self.assertTrue(c.delete("/api/library/"+doc["doc"]).json()["deleted"])
        self.assertNotIn("Ravenfern",str(storage.retrieve(BRIEF["idea"],"India")))

    def test_safe_defaults(self):
        self.assertEqual(self.client.post("/api/generate",json={**BRIEF,"budget":-1}).status_code,422)
        self.assertEqual(self.client.post("/api/generate",json=BRIEF,headers={"origin":"https://example.com"}).status_code,403)
        self.assertEqual(self.client.post("/api/library",files={"file":("invalid.pdf",b"")}).status_code,422)
        self.assertFalse(self.client.delete("/api/library/base").json()["deleted"])

    def test_review(self):
        s = {k:"Placeholder" for k in engine.FIELDS}
        s["demand"] = "There are 2 million farmers."
        s["costs"] = "Rent ₹5000"
        s["summary"] = "Our partner Plantix will supply the software."
        s["outreach"] = "Raise $50,000."
        s=engine.review(s,storage.retrieve(BRIEF["idea"],"India"), BRIEF)
        self.assertNotIn("Plantix",s["summary"])
        self.assertNotIn("$",s["outreach"])
        self.assertNotIn("million",s["demand"])
        self.assertNotIn("5000",s["costs"])

    def test_history_stream_and_delete(self):
        async def fixture(data):
            yield {"step":"research","count":5}
            yield {"step":"complete","strategy":{"title":"Fixture only"}}
        with patch.object(engine,"generate",fixture):
            response = self.client.post("/api/generate",json=BRIEF)
        last = json.loads(response.text.splitlines()[-1])
        self.assertEqual(self.client.get("/api/plans").json()[0]["id"], last["id"])
        path = "/api/plans/"+last["id"]
        self.assertEqual(self.client.get(path).json()["input"],BRIEF)
        self.assertTrue(self.client.delete(path).json()["deleted"])
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertFalse(app.lock.locked())

    def test_industry_relevance(self):
        for idea, wrong in [
            ("Maintenance for power plants", "Plantix"),
            ("Machine learning courses", "NIDHI PRAYAS 2.0"),
            ("Software to schedule restaurant staff", "FSSAI food licensing"),
        ]:
            self.assertNotIn(wrong, [r["title"] for r in storage.retrieve(idea, "Hyderabad")])
        storage.add_notes("a", "road.md", ["Hyderabad bicycle lanes and traffic"])
        self.assertNotIn("road.md", str(storage.retrieve("Tools for dental clinics", "Hyderabad")))
        storage.add_notes("b", "data.txt", ["crop disease farmers " * 600])
        refs = storage.retrieve(BRIEF["idea"], "Hyderabad")
        self.assertEqual(sum(r["title"] == "data.txt" for r in refs), 1)

    def test_sector_stage_and_pilot(self):
        for stage in ["Idea", "Prototype", "Launched"]:
            singular = engine.allocation(200000, "Software for a restaurant", stage)
            plural = engine.allocation(200000, "Software for restaurants", stage)
            self.assertEqual(singular, plural)
            self.assertEqual(singular["sector"], "Software")
        self.assertEqual(len({str(engine.allocation(10101, "tiffin", s)) for s in ("Idea","Prototype","Launched")}),3)
        a = defaults(dict(BRIEF, price=450, unit="subscription", units=20))
        steps = milestones(a)
        for field in ("revenue","test"):
            self.assertIn("450 per subscription",steps[field])
        self.assertIn("20 units",steps["month1"])
        self.assertIn("month-one buyers",steps["month3"])

    def generate_mock(self, done=True, reason="stop", mode="Full"):
        client = httpx.AsyncClient
        def send(request):
            props = json.loads(request.content)["format"]["properties"]
            result = {k: "Practical pilot for " + k for k in props}
            result.update(customers="Over 5 million people", risk="Only 3% will cancel")
            return httpx.Response(200, text=json.dumps({"done":done,"done_reason":reason,
                "message":{"content":json.dumps(result)},"eval_count":123})+"\n")
        def transport(**options):
            return client(transport=httpx.MockTransport(send),**options)
        with patch.object(engine.httpx,"AsyncClient",transport):
            res=self.client.post("/api/generate",json=dict(BRIEF,mode=mode))
        return json.loads(res.text.splitlines()[-1])

    def test_truncated_stream_not_saved(self):
        self.assertIn("error",self.generate_mock(False))
        self.assertIn("error",self.generate_mock(True, "length"))
        self.assertFalse(app.lock.locked())
        self.assertEqual(storage.history(),[])
        saved=self.generate_mock()
        self.assertEqual(saved["step"], "complete")
        self.assertNotIn("million",saved["strategy"]["customers"])
        self.assertNotIn("%",saved["strategy"]["risk"])

    def test_cash_flow_and_break_even(self):
        a=Assumptions(unit="meal",price=150,variable=90,fixed=30000,setup=5000,units=800,retention=60)
        f=forecasts(200000,a)
        self.assertEqual(f["breakeven"],500)
        self.assertEqual(f["margin"],60)
        base=f["scenarios"]["Base"]
        self.assertEqual(base["rows"][0]["profit"],18000)
        self.assertEqual(base["rows"][0]["cash"],213000)
        self.assertEqual(base["rows"][2]["cash"],base["net"]+200000)
        self.assertGreater(f["scenarios"]["Upside"]["net"],base["net"])
        a.variable=150
        self.assertIsNone(forecasts(1000,a)["breakeven"])
        self.assertGreater(forecasts(1000,a)["scenarios"]["Base"]["deficit"],0)

    def test_quick_version_comparison_and_restore(self):
        c=self.client
        sample=self.generate_mock(mode="Quick")
        path="/api/plans/"+sample["id"]
        old=c.get(path).json()
        self.assertEqual(old["input"]["mode"],"Quick")
        self.assertTrue(engine.FIELDS.keys() <= old["strategy"].keys())
        self.assertIn("threat",old["strategy"])
        a=dict(old["assumptions"],price=200,variable=270,units=12)
        self.assertIsNone(c.post(path+"/forecast",json=a).json()["finance"]["breakeven"])
        self.assertEqual(c.post(path+"/forecast",json=dict(a,units=-1)).status_code,422)
        response=c.post(path+"/versions",json={"title":"New trial", "assumptions":a})
        newpath="/api/plans/"+response.json()["id"]
        new=c.get(newpath).json()
        self.assertEqual(new["parent"],old["id"])
        self.assertIn("New trial",new["strategy"]["outreach"])
        self.assertIn("12 units",new["strategy"]["month1"])
        self.assertEqual(c.get(path).json(),old)
        self.assertEqual(len(c.get("/api/plans?q=new%20trial&stage=Idea").json()),1)
        self.assertEqual(len(c.get("/api/plans?limit=1&offset=1").json()),1)
        answer=c.post(newpath+"/assistant",json={"task":"chat","question":"Can we break even?"}).json()
        self.assertIn("unreachable",answer["answer"])
        restored=c.post("/api/restore",json=new)
        self.assertEqual(restored.status_code,200,restored.text)
        copy=c.get("/api/plans/"+restored.json()["id"]).json()
        self.assertEqual(copy["strategy"],new["strategy"])
        self.assertNotEqual(copy["id"],new["id"])
        new["sources"][0]["url"]="file:///invalid"
        self.assertEqual(c.post("/api/restore",json=new).status_code,422)

    def test_assistant_and_edit_validation(self):
        plan=self.generate_mock()
        path="/api/plans/"+plan["id"]
        self.assertEqual(self.client.post(path+"/versions",json={"changes":{"month1":"unsafe"}}).status_code,422)
        self.assertEqual(self.client.post(path+"/assistant",json={"task":"chat","question":""}).status_code,422)
        with patch.object(engine,"respond",return_value="A test answer") as adapter:
            result=self.client.post(path+"/assistant",json={"task":"translate","language":"Hindi","field":"risk"})
            self.assertEqual(result.json()["answer"],"A test answer")
            self.assertEqual(adapter.call_args.args[0]["id"],plan["id"])
        self.assertFalse(app.lock.locked())

    def test_research_is_opt_in(self):
        client=httpx.AsyncClient
        def search(request):
            self.assertEqual(request.url.host,"en.wikipedia.org")
            self.assertEqual(request.url.params["srsearch"],"Agriculture")
            return httpx.Response(200,json={"query":{"search":[dict(title="Farming",pageid=45,
                snippet="Farmers discuss <span>crop disease</span> prevention and supplies.")]}})
        with patch.object(app.httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(search),**kw)):
            results=self.client.post("/api/research",json={"term":"Agriculture"}).json()
        self.assertNotIn("<span>",results[0]["body"])
        self.assertFalse(storage.library()["documents"])
        self.assertEqual(self.client.post("/api/research/save",json=results[0]).status_code,200)
        self.assertEqual(storage.retrieve(BRIEF["idea"],"India")[0]["url"],"https://en.wikipedia.org/?curid=45")

    def test_hybrid_synonym_candidate(self):
        storage.add_notes("b","field.txt",["Plant illnesses recognised from photographs."])
        import semantic
        class Similar:
            def __matmul__(self, other):
                return .8
        with patch.object(semantic,"available",return_value=True), patch.object(semantic,"vector",return_value=Similar()):
            rows=storage.retrieve("identify crop disease using camera","Pune")
            self.assertEqual(rows[0]["title"],"field.txt")
            self.assertEqual(rows[0]["method"],"MiniLM + keywords")

    def test_legacy_snapshot_read_preserves_original(self):
        record=self.generate_mock()
        record.pop("assumptions")
        record["id"]="previous"
        for k in ("strength","weakness","opportunity","threat"):
            record["strategy"].pop(k)
        storage.save(record)
        storage.init()
        self.assertTrue(self.client.get("/api/plans/previous").json()["illustrative"])
        self.assertNotIn("assumptions",storage.read_plan("previous"))

    def test_busy_guard_and_assistant_failure(self):
        c=self.client
        plan=self.generate_mock()
        url="/api/plans/"+plan["id"]+"/assistant"
        with patch.object(app.lock,"locked",return_value=True):
            self.assertEqual(c.post("/api/generate",json=BRIEF).status_code,409)
            self.assertEqual(c.post(url,json={"task":"chat","question":"Next steps?"}).status_code,409)
        with patch.object(engine,"respond",side_effect=ValueError("incomplete")):
            self.assertEqual(c.post(url,json={"task":"rewrite","field":"risk"}).status_code,502)
        self.assertFalse(app.lock.locked())

    def test_manual_note_and_research_fallback(self):
        note={"title":"Field research","url":"https://example.org/interviews",
              "body":"Farmers report crop disease in interviews."}
        c=self.client
        self.assertEqual(c.post("/api/research/note",json=note).status_code,200)
        got=storage.retrieve(BRIEF["idea"],"Hyderabad")[0]
        self.assertEqual(got["url"],note["url"])
        self.assertEqual(c.post("/api/research/note",json=dict(note,url="file:///abc")).status_code,422)
        client=httpx.AsyncClient
        mock=httpx.MockTransport(lambda req:httpx.Response(403))
        with patch.object(app.httpx,"AsyncClient",lambda **kw:client(transport=mock,**kw)):
            result=c.post("/api/research",json={"term":"Agriculture"})
            self.assertEqual(result.status_code,502)
            self.assertIn("add a note",result.json()["detail"])
        self.assertEqual(len(storage.library()["documents"]),1)

    def test_no_invented_benchmark_findings(self):
        data=dict(BRIEF,idea="Weekly tiffin delivery to students")
        refs=storage.retrieve(data["idea"],data["location"])
        s=dict.fromkeys(engine.FIELDS,"Initial proposal")
        s.update(competition="Swiggy is slower and more expensive.",evidence="Open Government Data India proves demand.")
        reviewed=engine.review(s,refs,data)
        self.assertIn("Swiggy",reviewed["competition"])
        self.assertNotIn("slower",reviewed["competition"])
        self.assertNotIn("proves",reviewed["evidence"])
