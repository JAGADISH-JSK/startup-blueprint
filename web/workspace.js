const post=(path,data)=>api(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
function downloadText(filename,body,type){
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([body],{type}));
  link.download=filename;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);
}
function applyTheme(dark){
  document.documentElement.classList.toggle("dark",dark);
  $("#theme").setAttribute("aria-pressed",String(dark));
  try{localStorage.setItem("blueprint.theme",dark?"dark":"light");}catch{}
}
try{applyTheme(localStorage.getItem("blueprint.theme")==="dark");}catch{}
$("#theme").onclick=()=>applyTheme(!document.documentElement.classList.contains("dark"));

function renderSaved(){
  const area=$("#saved");
  area.innerHTML=heading("My blueprints","Search by title or idea. Select two saved plans to compare.")+`
  <div class="tools card panel">
    <input type="search" aria-label="Search blueprints" placeholder="Search plans" id="query">
    <select aria-label="Stage" id="filter"><option value="">All stages</option><option>Idea</option><option>Prototype</option><option>Launched</option></select>
    <button class="secondary" id="compare" disabled>Compare (0/2)</button>
    <button class="secondary" id="import">Restore JSON</button><input type="file" id="backup" accept=".json" hidden>
  </div><div id="comparison"></div><div class="list" id="results"></div>
  <div class="actions"><button class="secondary" id="prev">Previous</button><button class="secondary" id="next">Next</button></div>`;
  let offset=0, request=0, timer;
  const selected=new Set(), results=$("#results"), compare=$("#compare");
  async function loadRows(){
    const seq=++request;
    try{
      const params=new URLSearchParams({q:$("#query").value,stage:$("#filter").value,limit:11,offset});
      const rows=await api("plans?"+params);
      if(seq!==request||!results.isConnected)return;
      $("#prev").disabled=!offset;$("#next").disabled=rows.length<=10;
      results.innerHTML=rows.length?rows.slice(0,10).map(r=>`
        <div class="card row">
          <input type="checkbox" value="${r.id}" aria-label="Compare ${esc(r.title)}" ${selected.has(r.id)?"checked":""}>
          <div class="row-main"><small>${date(r.created)} · ${esc(r.stage)} · ${esc(r.location)} · ${money(r.budget)}${r.parent?" · Revision":""}</small>
          <br><a class="open" href="#report/${r.id}">${esc(r.title)}</a><p>${esc(r.idea)}</p>
          <div class="actions"><button data-copy="${r.id}">Duplicate</button><button data-rename="${r.id}">Rename as new version</button></div></div>
          ${del(r.id,"blueprint")}</div>`).join(""):'<div class="panel card">No matching plans. <a href="#create">Create a blueprint →</a></div>';
    }catch(e){results.textContent=e.message;}
  }
  $("#query").oninput=()=>{offset=0;clearTimeout(timer);timer=setTimeout(()=>{if(results.isConnected)loadRows();},180);};
  $("#filter").onchange=()=>{offset=0;loadRows();};
  $("#prev").onclick=()=>{offset=Math.max(0,offset-10);loadRows();};
  $("#next").onclick=()=>{offset+=10;loadRows();};
  results.onchange=e=>{
    const box=e.target;
    if(box.checked&&selected.size===2){box.checked=false;return;}
    if(box.checked)selected.add(box.value);else selected.delete(box.value);
    compare.disabled=selected.size!==2;compare.textContent=`Compare (${selected.size}/2)`;
    $("#comparison").innerHTML="";
  };
  results.onclick=async e=>{
    const {copy,rename}=e.target.dataset;
    if(!copy&&!rename)return;
    const title=rename?prompt("Name for the new version"):null;
    if(rename&&!title?.trim())return;
    try{
      const res=await post("plans/"+(copy||rename)+"/versions",title?{title}:{});
      location.hash="report/"+res.id;
    }catch(err){notice("Could not create version",err.message);}
  };
  compare.onclick=async()=>{
    try{
      const pair=await Promise.all([...selected].map(id=>api("plans/"+id)));
      const fields={"Idea":p=>p.input.idea,"Budget":p=>money(p.input.budget),"Customer":p=>p.strategy.customers,
        "Value":p=>p.strategy.value,"Risk":p=>p.strategy.risk,"Price per unit":p=>money(p.assumptions.price)+" / "+p.assumptions.unit,
        "90-day net cash flow":p=>money(p.finance.scenarios.Base.net),"Readiness":p=>p.assessment.score+"/100"};
      $("#comparison").innerHTML=`<div class="panel card"><h2>Plan comparison</h2><div class="table-wrap"><table><thead><tr><th>Measure</th>${pair.map(p=>"<th>"+esc(p.strategy.title)+"</th>").join("")}</tr></thead><tbody>${Object.entries(fields).map(([name,fn])=>`<tr><th>${name}</th>${pair.map(p=>"<td>"+esc(fn(p))+"</td>").join("")}</tr>`).join("")}</tbody></table></div><p>Financial scenarios use editable assumptions. Older plans start with examples.</p></div>`;
      $("#comparison").scrollIntoView();
    }catch(e){notice("Could not compare",e.message);}
  };
  $("#import").onclick=()=>$("#backup").click();
  $("#backup").onchange=async e=>{
    const f=e.target.files[0];if(!f)return;
    try{
      if(f.size>1000000)throw Error("Use a blueprint JSON file under 1 MB.");
      const res=await post("restore",JSON.parse(await f.text()));
      location.hash="report/"+res.id;
    }catch{notice("Restore failed","Select a valid Blueprint JSON backup under 1 MB.");}
  };
  loadRows();
}
