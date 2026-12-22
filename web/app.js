const $ = selector => document.querySelector(selector);
const icons = {
  plus:"M12 4v16M4 12h16",
  folder:"M2 7V5a2 2 0 0 1 2-2h6l3 4h7a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2ZM2 10h20",
  database:"M3 6a9 4 0 1 0 18 0 9 4 0 1 0-18 0v12a9 4 0 0 0 18 0V6M3 12a9 4 0 0 0 18 0",
  chevron:"m6 9 6 6 6-6", right:"M3 12h18m-7-7 7 7-7 7",
  pencil:"M15 5l4 4M3 21l5-1L21 7a2 2 0 0 0 0-3l-1-1a2 2 0 0 0-3 0L4 16Z",
  leaf:"M3 21 15 9M5 19C0 4 15 8 21 3c0 14-4 19-16 16Z",
  book:"M2 5q5-2 10 2 5-4 10-2v14q-5-2-10 2-5-4-10-2ZM12 7v14",
  food:"M4 3v6a3 3 0 0 0 6 0V3M7 3v18M19 21V3q-5 3-5 11h5",
  pin:"M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
  bulb:"M9 17c0-3-4-4-4-9a7 7 0 0 1 14 0c0 5-4 6-4 9ZM10 21h4",
  box:"m12 2 9 5v10l-9 5-9-5V7ZM3 7l9 5 9-5m-9 5v10M7 5l9 5",
  rocket:"M8 13Q12 2 22 2q0 10-11 14ZM9 10H3l4-4h5M14 15v6l4-4v-5M6 15q-4 1-4 7 6 0 7-4M16 8h.5",
  spark:"M10 3Q9 11 2 12q7 1 8 9 1-8 8-9-7-1-8-9ZM19 2v6m-3-3h6M19 17v5m-2.5-2.5h5",
  lock:"M6 10h12q2 0 2 2v8H4v-8q0-2 2-2ZM7 10V7a5 5 0 0 1 10 0v3M12 14v2",
  grid:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  chart:"M3 3v18h18M7 16v-5m5 5V6m5 10V9",
  wallet:"M21 8H5a2 2 0 0 1 0-4h13v4M3 6v12a2 2 0 0 0 2 2h16ZM21 12h-6v4h6",
  flag:"M5 22V3c6-5 9 5 16 0v11c-7 5-10-5-16 0",
  users:"M12 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM1 21v-2q0-4 7-4t7 4v2M16 4a4 4 0 0 1 0 8m1 3q6 0 6 6",
  shield:"M12 2 3 6q0 13 9 16 9-3 9-16ZM8 12l3 3 5-6",
  cpu:"M5 5h14v14H5ZM9 9h6v6H9ZM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
  trash:"M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"
};
const icon = name => '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[name]+'"/></svg>';
document.querySelectorAll("[data-icon]").forEach(i=>i.innerHTML=icon(i.dataset.icon));
function esc(s) {
  const span=document.createElement("span");
  span.textContent=String(s);
  return span.innerHTML.replaceAll('"',"&quot;").replaceAll("'","&#39;");
}
const money = n => (n<0?"−₹":"₹")+Math.abs(Number(n)).toLocaleString("en-IN");
const date = s => new Date(s).toLocaleDateString("en-IN",{day:"numeric",month:"short",year:"numeric"});
const heading = (title,desc)=>'<div class="heading"><h1>'+title+'</h1><p>'+desc+'</p></div>';
let controller, plan, online, semanticReady=false, busy=false, routeId=0, checking=false;
const draftKey="blueprint.draft.v2";
const briefForm=$("#brief");
function saveDraft(){
  try{
    localStorage.setItem(draftKey,JSON.stringify(Object.fromEntries(new FormData(briefForm))));
    $("#draftNote").textContent="Draft saved on this device";
  }catch{$("#draftNote").textContent="Draft storage unavailable";}
}
briefForm.addEventListener("input",saveDraft);
$("#clearDraft").onclick=()=>{
  briefForm.reset();
  $("#budget").setCustomValidity("");$("#idea").setCustomValidity("");
  $("#count").textContent="0 / 800";$("#alert").hidden=true;
  $(".optional").open=false;
  try{localStorage.removeItem(draftKey);}catch{}
  $("#draftNote").textContent="";$("#idea").focus();
};

async function api(path,options={}) {
  const response = await fetch("/api/"+path,{...options,headers:{"X-Blueprint":"local",...options.headers}});
  if(!response.ok){
    const {detail} = await response.json();
    throw Error(typeof detail==="string"?detail:(detail?.[0]?.loc?.at(-1)||"Input")+" · "+(detail?.[0]?.msg||"Check your input."));
  }
  return path==="generate"?response:response.json();
}
function notice(title,info){
  $("#detail").innerHTML="<h2>"+esc(title)+"</h2><p>"+esc(info)+"</p>";
  $("#info").showModal();
}
async function check(){
  if(checking)return;
  checking=true;
  try{const state=await api("status");online=state.status;busy=state.busy;semanticReady=state.semantic;}catch{online="unavailable";busy=false;}
  checking=false;
  $(".generate").disabled=busy||online!=="ready"||!!controller;
  $("#availability").textContent=busy?"Granite is busy. Your draft will wait here.":online==="ready"?"Allow about 1–3 minutes on CPU.":"Generation unavailable. Select the model status for help.";
  $("#status").classList.toggle("online",online==="ready"&&!busy);
  $("#model").textContent=busy?"Granite busy":({ready:"Granite 4.0 Micro",missing:"Install Granite",offline:"Ollama offline",unavailable:"App offline"})[online];
}
$("#status").onclick=async()=>{
  await check();
  notice("IBM Granite 4.0 Micro",busy?"Another task is running. This page will check again automatically.":({
    ready:"Ready on this device. Ollama runs one plan at a time and releases the model after 45 seconds of inactivity. The app searches local sources and saves completed plans on this computer. "+(semanticReady?"MiniLM is available for local document search.":"Document search uses keywords."),
    missing:"Install the model using ollama pull granite4:micro in your local Ollama setup. See README.md.",
    offline:"Ollama is not responding. Close the app console and run Start.cmd again.",
    unavailable:"Start the local server with Start.cmd and reload this page."
  })[online]);
};
function show(page){
  document.querySelectorAll("main>section").forEach(s=>s.hidden=s.id!==page);
  document.querySelectorAll("nav a").forEach(a=>{
    const active=a.dataset.page===({report:"saved",writing:"create"}[page]||page);
    a.classList.toggle("active",active);
    if(active)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");
  });
  window.scrollTo(0,0);
}
async function route(){
  const version=++routeId;
  const [page,id]=location.hash.slice(1).split("/");
  const view=page==="saved"||page==="library"||page==="report"?page:"create";
  if(controller){show("writing");return;}
  if(view==="create"){show(view);return;}
  $("#"+view).innerHTML='<div class="heading">Loading…</div>';
  show(view);
  try{
    if(view==="saved"){renderSaved();return;}
    const result=await api(view==="library"?"library":"plans/"+encodeURIComponent(id));
    if(version!==routeId)return;
    if(view==="library")renderLibrary(result);
    else renderPlan(result);
  }catch(e){$("#"+view).innerHTML=heading("Unable to load",esc(e.message));}
}
function fill(data,restore=false){
  briefForm.reset();
  for(const [key,value] of Object.entries(data)){
    const control=briefForm.elements.namedItem(key);
    if(control&&value!=null)control.value=key==="budget"&&!restore?Number(value).toLocaleString("en-IN"):value;
  }
  $("#idea").dispatchEvent(new Event("input"));
  $("#budget").dispatchEvent(new Event("input"));
  $(".optional").open=["industry","customer","team","unit","price","units"].some(k=>data[k]&&data[k]!=="Auto");
  $("#alert").hidden=true;
  if(!restore)saveDraft();
}
function initDraft(){
  try{
    const raw=localStorage.getItem(draftKey);
    if(raw){fill(JSON.parse(raw),true);$("#draftNote").textContent="Draft restored from this device";}
  }catch{}
}
setInterval(()=>{if(!document.hidden&&!controller)check();},5000);
window.addEventListener("focus",check);
const examples=[
  "An app that helps small farmers identify crop diseases from photos and get advice from local agronomists in Telugu.",
  "An online coaching service that pairs engineering students with alumni for practice interviews and feedback in regional languages.",
  "A weekly tiffin subscription that delivers affordable lunches from home cooks to college students by bicycle."
];
document.querySelectorAll("[data-example]").forEach(button=>button.onclick=()=>{
  $("#idea").value=examples[Number(button.dataset.example)];
  $("#idea").dispatchEvent(new Event("input"));saveDraft();$("#idea").focus();
});
$("#idea").oninput=()=>{
  $("#count").textContent=$("#idea").value.length+" / 800";
  $("#idea").setCustomValidity($("#idea").value.trim().length<12?"Describe your idea in at least 12 characters.":"");
};
$("#budget").oninput=e=>{
  const raw=e.target.value.replaceAll(",","");
  const validGrouping=/^\d+$|^\d{1,2}(,\d\d)*,\d{3}$|^\d{1,3}(,\d{3})+$/.test(e.target.value);
  e.target.setCustomValidity(validGrouping&&+raw>=1000&&+raw<=1e9?"":"Use whole rupees from ₹1,000 to ₹100 crore.");
};
$("#budget").onblur=e=>{
  if(e.target.validity.valid)e.target.value=Number(e.target.value.replaceAll(",","")).toLocaleString("en-IN");
};
$("#cancel").onclick=()=>controller?.abort();
$("#brief").onsubmit=async event=>{
  event.preventDefault();
  if(controller||busy||online!=="ready")return;
  const data=Object.fromEntries(new FormData(event.target));
  data.budget=Number(data.budget.replaceAll(",",""));
  for(const key of ["price","units"]){if(data[key])data[key]=Number(data[key]);else delete data[key];}
  controller=new AbortController();$("#early").textContent="";saveDraft();
  const submitted=JSON.stringify(Object.fromEntries(new FormData(briefForm)));
  $("#alert").hidden=true;
  show("writing");
  const start=Date.now();
  let tokens=0, result, count=0;
  const clock=()=>$("#timing").textContent=Math.floor((Date.now()-start)/1000)+"s elapsed · "+(tokens?tokens+" text chunks":"Running locally");
  clock();const timer=setInterval(clock,1000);
  $("#step").textContent="Searching the local knowledge base…";
  try{
    const res=await api("generate",{method:"POST",signal:controller.signal,body:JSON.stringify(data),headers:{"Content-Type":"application/json"}});
    let buffer="";
    for await(const chunk of res.body.pipeThrough(new TextDecoderStream())){
      const lines=(buffer+chunk).split("\n");buffer=lines.pop();
      for(const line of lines.filter(Boolean)){
        const msg=JSON.parse(line);
        if(msg.error)throw Error(msg.error);
        if(msg.step==="research"){count=msg.count;$("#early").innerHTML="<strong>"+esc(msg.sector)+" · "+money(data.budget)+"</strong><p>"+esc(msg.pilot.revenue)+"</p><p>"+esc(msg.pilot.month1)+"</p>";$("#step").textContent=count+" references selected. Loading Granite…";}
        if(msg.step==="writing"){tokens=msg.chunks;$("#step").textContent="Drafting your plan with "+count+" local references…";clock();}
        if(msg.step==="complete"){result=msg;
          try{if(submitted===localStorage.getItem(draftKey)){localStorage.removeItem(draftKey);$("#draftNote").textContent="";}}catch{}
        }
      }
    }
    if(!result)throw Error("Connection interrupted. Check My blueprints before trying again.");
  }catch(e){
    if(e.name!=="AbortError"){$("#alert").textContent=e.message;$("#alert").hidden=false;}
  }finally{
    clearInterval(timer);controller=null;
    const next=result?"#report/"+result.id:"#create";
    if(location.hash===next)route();else location.hash=next;
    check();
  }
};
function del(id,what){
  return '<button class="delete" aria-label="Delete '+what+'" data-remove="'+id+'">'+icon("trash")+'</button>';
}
function entry(r){
  const title=esc(r.title);
  return '<div class="entry"><small>'+(r.ref?"["+esc(r.ref)+"] ":"")+esc(r.category)+(r.method?" · "+esc(r.method):"")+(r.checked?" · Checked "+esc(r.checked):"")+(r.page?" · "+esc(r.page):"")+'</small><br>'+
    (r.url?'<a target="_blank" rel="noopener noreferrer" href="'+esc(r.url)+'">'+title+' ↗</a>':'<strong>'+title+'</strong>')+'<p>'+esc(r.body)+'</p></div>';
}
function renderLibrary(data){
  $("#library").innerHTML=heading("Knowledge base","Searchable notes and your own documents feed the local model.")+
  '<div class="panel card"><h2>Your research</h2><p>Add competitor notes, policy documents or market research. Use trusted files only. Matching excerpts may be saved with a blueprint.</p>'+
  '<form id="upload"><input id="file" aria-label="Research document" type="file" required accept=".pdf,.txt,.md"><p>Text PDF up to 75 pages, TXT or Markdown · 5 MB maximum</p><button class="secondary">Add document</button></form>'+
  data.documents.map(d=>'<div class="line"><div><strong>'+esc(d.title)+'</strong><p>'+d.chunks+' searchable excerpts</p></div>'+del(d.doc,"document")+'</div>').join("")+'</div>'+
  '<div class="panel card"><h2>Built-in references · '+data.sources.length+'</h2><p>Curated summaries for India. Check current details on the linked sites. Opening links requires internet.</p>'+data.sources.map(entry).join("")+'</div>';
  const onlineSearch=document.createElement("div");
  onlineSearch.className="card panel";
  onlineSearch.innerHTML='<h2>Optional online research</h2><p>Search sends only the topic you enter here to English Wikipedia. Use public terms. Review excerpts and confirm details with primary sources.</p><form class="controls"><label>Public topic<input required minlength="3" maxlength="100" placeholder="e.g. Cold chain"></label><button class="secondary">Search Wikipedia</button></form><div role="status"></div>';
  $("#library").insertBefore(onlineSearch,$("#library").lastElementChild);
  onlineSearch.querySelector("form").onsubmit=async event=>{
    event.preventDefault();
    const results=onlineSearch.querySelector("[role=status]");
    results.textContent="Searching…";
    const button=event.target.querySelector("button");button.disabled=true;
    try{
      const rows=await post("research",{term:event.target.querySelector("input").value.trim()});
      results.innerHTML=rows.map((r,i)=>entry({...r,category:"Wikipedia",url:"https://en.wikipedia.org/?curid="+r.pageid})+'<button class="secondary" data-add="'+i+'">Save excerpt locally</button>').join("")||"No matches found.";
      results.querySelectorAll("button").forEach(b=>b.onclick=async()=>{
        b.disabled=true;
        try{await post("research/save",rows[b.dataset.add]);b.textContent="Saved";if(results.isConnected)route();}
        catch(err){notice("Could not save",err.message);b.disabled=false;}
      });
    }catch(err){
      results.textContent=err.message+" ";
      const link=document.createElement("a");
      link.href="https://en.wikipedia.org/wiki/Special:Search?search="+encodeURIComponent(event.target.querySelector("input").value);
      link.rel="noopener noreferrer";link.target="_blank";link.textContent="Search in browser ↗";results.append(link);
    }finally{button.disabled=false;}
  };
  const manual=document.createElement("div");
  manual.className="panel card editor";
  manual.innerHTML='<h2>Add a source note</h2><p>Paste a link and your own summary. The app stores these locally without fetching the link.</p><form><label>Source name<input name="title" maxlength="110" required></label><label>Source link<input type="url" name="url" maxlength="500" placeholder="https://" required></label><label>Note<textarea name="body" required minlength="15" maxlength="4000"></textarea></label><div class="actions"><button class="secondary">Save source</button></div></form>';
  onlineSearch.after(manual);
  manual.querySelector("form").onsubmit=async e=>{
    e.preventDefault();
    try{await post("research/note",Object.fromEntries(new FormData(e.target)));if(manual.isConnected)route();}
    catch(err){notice("Could not save note",err.message);}
  };
  $("#upload").onsubmit=async e=>{
    e.preventDefault();
    const file=$("#file").files[0], button=e.target.querySelector("button");
    if(file.size>5000000)return notice("File too large","Choose a file smaller than 5 MB.");
    const body=new FormData();body.append("file",file);button.disabled=true;button.textContent="Indexing…";
    try{await api("library",{method:"POST",body});route();}
    catch(err){notice("Could not add document",err.message);}
    finally{button.disabled=false;button.textContent="Add document";}
  };
}
document.addEventListener("click",async e=>{
  const b=e.target.closest("[data-remove]");if(!b)return;
  const doc=b.closest("#library");
  if(!confirm(doc?"Remove this document from future searches? Saved plans keep their excerpts.":"Delete this saved blueprint permanently?"))return;
  try{await api((doc?"library/":"plans/")+b.dataset.remove,{method:"DELETE"});route();}
  catch(err){notice("Could not delete",err.message);}
});
