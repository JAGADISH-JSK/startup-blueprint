const labels={
  title:"Title",summary:"Summary",customers:"Customer segments",value:"Value proposition",channels:"Channels",
  relationships:"Customer relationships",revenue:"Revenue streams",activities:"Key activities",resources:"Key resources",
  partners:"Key partners",costs:"Cost structure",demand:"Customer interview",competition:"Alternatives",test:"Test the advantage",
  month1:"Days 1–30",month2:"Days 31–60",month3:"Days 61–90",risk:"Main risk",outreach:"Draft pitch",
  evidence:"How to use the evidence",strength:"Strength",weakness:"Weakness",opportunity:"Opportunity",threat:"Threat"
};
const canvasKeys=["partners","activities","resources","value","relationships","channels","customers","costs","revenue"];
const milestones=["month1","month2","month3"];
const swot=["strength","weakness","opportunity","threat"];
const locked=new Set(["revenue","test","outreach",...milestones]);
const palette=["#3857e7","#089680","#8457c6","#e38b25","#64748b"];
const languageOptions="<option>English</option><option>Hindi</option><option>Telugu</option><option>Tamil</option><option>Kannada</option>";
const assumptionsLabels={unit:"Unit of sale",price:"Price per unit (₹)",variable:"Variable cost per unit (₹)",fixed:"Monthly fixed cost (₹)",setup:"One-time setup (₹)",units:"Month-one units",retention:"Retention target (%)"};

function financialView(finance,assessment,a,budget){
  const {scenarios,margin,breakeven}=finance;
  const base=scenarios.Base;
  const max=Math.max(1,...base.rows.flatMap(r=>[r.revenue,r.expenses]));
  const metric=(name,value)=>`<div class="cell"><small>${name}</small><h3>${value}</h3></div>`;
  const warnings=[];
  if(margin<=0)warnings.push("Sales cannot cover fixed expenses at this price. Check variable cost.");
  if(base.spend>budget)warnings.push("Planned spending exceeds the original ceiling by "+money(base.spend-budget)+". Review costs before relying on sales receipts.");
  if(base.deficit)warnings.push("The base case has a cash shortfall of "+money(base.deficit)+".");
  return `<p>${money(a.price)} per ${esc(a.unit)} · ${money(a.variable)} variable cost · ${money(a.fixed)} fixed monthly · ${money(a.setup)} setup · ${a.retention}% retention goal</p>
  <div class="report-grid">${metric("Contribution per unit",money(margin))}${metric("Monthly break-even",breakeven===null?"Unreachable":breakeven.toLocaleString("en-IN")+" units")}${metric("Cash after 90 days",money(base.rows[2].cash))}</div>
  ${warnings.length?'<div class="alert">'+warnings.join(" ")+"</div>":""}
  <h3>Monthly cash flow</h3><p><b class="income">Revenue</b> and <b class="expense">expenses</b> · Base case</p>
  ${base.rows.map(r=>`<div class="graph"><small>Month ${r.month}</small><div><div class="meter"><span style="width:${100*r.revenue/max}%"></span></div><div class="meter"><span style="background:#d98923;width:${100*r.expenses/max}%"></span></div></div></div>`).join("")}
  <div class="table-wrap"><table><thead><tr><th>Month</th><th>Units</th><th>Revenue</th><th>Expenses</th><th>Profit</th><th>Cash</th></tr></thead>
  <tbody>${base.rows.map(r=>`<tr><th>${r.month}</th><td>${r.units}</td>${[r.revenue,r.expenses,r.profit,r.cash].map(v=>"<td>"+money(v)+"</td>").join("")}</tr>`).join("")}</tbody></table></div>
  <h3>Sales scenarios</h3><p>Volumes grow from one to two to three times first-month sales. Compare 75%, 100% and 125% of those volumes.</p>
  <div class="table-wrap"><table><thead><tr><th>Case</th><th>90-day spend</th><th>Net cash flow</th><th>Cash gap</th><th>Runway after day 90</th></tr></thead><tbody>
  ${Object.entries(scenarios).map(([name,r])=>`<tr><th>${name}</th><td>${money(r.spend)}</td><td>${money(r.net)}</td><td>${money(r.deficit)}</td><td>${r.deficit?"Funding needed":r.runway==null?"No monthly burn":r.runway+" months"}</td></tr>`).join("")}
  </tbody></table></div><p>Opening cash equals the budget less setup. Receipts and expenses settle each month. Runway assumes month-three spending and sales continue. Taxes, credit terms and financing are excluded.</p>
  <h3>Pilot readiness · ${assessment.score}/100</h3><p>Share of seven checks passed, rounded. This measures planning gaps and uses your scenario assumptions. It cannot predict success.</p>
  <ul class="checks">${assessment.checks.map(r=>`<li><strong>${r.met?"✓":"○"} ${esc(r.label)}</strong> · ${r.met?"Met":esc(r.action)}</li>`).join("")}</ul>`;
}

function budgetView(data){
  const items=Object.entries(data.budget.items);
  let start=0;
  const slices=items.map(([,v],i)=>{
    const end=start+v/data.input.budget*100;
    const part=palette[i]+" "+start+"% "+end+"%";start=end;return part;
  });
  return `<p>Illustrative allocation for ${esc(data.budget.profile.toLowerCase())}. Confirm real quotes. The cash-flow model below checks your proposed spending independently.</p>
  <div class="allocation"><div aria-hidden="true" class="ring" style="background:conic-gradient(${slices.join(",")})"><span>90 days</span></div>
  <div>${items.map(([name,value],i)=>`<div class="line"><span><i class="swatch" style="background:${palette[i]}"></i>${esc(name)}</span><strong>${money(value)}</strong></div>`).join("")}
  <div class="line"><b>Total budget</b><b>${money(data.input.budget)}</b></div></div></div>`;
}

function renderPlan(data){
  plan=data;
  const {strategy:s,input,metrics,budget,sources,assumptions:a,finance,assessment}=data;
  const panel=$("#report");
  sources.forEach((r,i)=>r.ref=i+1);
  const sections=[];
  const section=(title,short,body)=>{
    sections.push(short);
    return `<details class="report-section card" open><summary><span>0${sections.length}</span> ${title}</summary>${body}</details>`;
  };
  const passage=k=>`<h3>${labels[k]}</h3><p>${esc(s[k]||"Add this passage using Edit report.")}</p>`;
  const grid=(keys,type)=>`<div class="report-grid ${type}">${keys.map(k=>`<div class="cell ${k}">${passage(k)}</div>`).join("")}</div>`;
  const refs=(...categories)=>sources.filter(r=>categories.includes(r.category)).map(entry).join("");
  const named=sources.filter(r=>r.category==="Competitors");
  const inputs=Object.entries(assumptionsLabels).map(([key,name])=>`<label>${name}<input required name="${key}" value="${esc(a[key])}" ${key==="unit"?'maxlength="45"':`type="number" step="1" min="${["fixed","setup","variable"].includes(key)?0:1}" max="${({price:1e8,variable:1e8,units:1e6,retention:100})[key]||1e9}"`}></label>`).join("");
  const body=[
    section("Business model canvas","Canvas",grid(canvasKeys,"canvas")),
    section("Market &amp; competition","Market",passage("demand")+`<p>Count reachable buyers in ${esc(input.location)}. Multiply that count by the share who paid in the pilot, then by the tested price.</p>
    <div class="table-wrap"><table><thead><tr><th>Alternative</th><th>Comparison or test</th></tr></thead><tbody>
    ${named.map(r=>`<tr><th>${esc(r.title)} [${r.ref}]</th><td>${esc(r.body)}</td></tr>`).join("")}
    <tr><th>Current workaround</th><td>${esc(s.competition)}</td></tr><tr><th>Our pilot</th><td>${esc(s.test)}</td></tr></tbody></table></div>
    ${named.length?"":"<p>No named competitor matched. Ask buyers which alternative they last paid for.</p>"}${refs("Market","Competitors","Channels")}`),
    section("Budget &amp; feasibility","Financials",budgetView(data)+`
    <h3>Model your pilot</h3><p>${data.illustrative?"This older plan uses sample figures here. Saving a scenario replaces the original pilot targets in a new version.":"Start with these illustrative assumptions and replace them with actual quotes."}</p>
    <form id="calculator" class="interactive"><div class="controls">${inputs}</div>
    <div class="actions"><button class="secondary" value="calculate">Recalculate</button><button class="primary" value="save">Save scenario as version</button></div><p role="status" id="calcStatus"></p></form>
    <div id="figures">${financialView(finance,assessment,a,input.budget)}</div>`),
    section("90-day launch plan","Roadmap",grid(milestones,"timeline")+passage("risk")),
    section("SWOT analysis","SWOT",grid(swot,"swot")),
    section("Funding &amp; outreach","Funding",passage("outreach")+refs("Funding","Investors","Incubators")),
    section("Government schemes &amp; approvals","Schemes",refs("Schemes","Recognition","Approvals")),
    section("Research notes","Evidence",`<h3>Original idea</h3><p>${esc(input.idea)}</p>${input.team?"<h3>Team</h3><p>"+esc(input.team)+"</p>":""}
    ${passage("evidence")}${refs("Your research","Strategy")}
    <small>${sources.length} sources retrieved · ${data.imported?"Imported snapshot":esc(metrics.model||"Granite")+" · "+esc(metrics.seconds??"—")+"s · "+esc(metrics.tokens??"—")+" tokens"}</small>
    ${data.adjusted?.length?`<p>Automatic checks replaced or aligned these fields: ${data.adjusted.map(k=>labels[k]).join(", ")}.</p>`:""}
    ${data.edited?.length?`<p>Founder edits: ${data.edited.map(k=>labels[k]).join(", ")}.</p>`:""}`)
  ].join("");
  panel.innerHTML=`<div class="actions">
    <button class="secondary" id="edit">Edit inputs</button><button class="secondary" id="revise">Edit report</button>
    <button class="secondary" id="download">Markdown</button><button class="secondary" id="json">Backup JSON</button>
    <button class="secondary" id="slides">Pitch deck</button><button class="primary" id="print">Print / Save PDF</button>
    <button class="secondary" id="ask">Ask Granite</button></div>
    <div id="output"><div class="heading"><small class="kicker">${input.mode==="Quick"?"Quick draft · ":""}${esc(input.stage)} · ${esc(budget.sector||"Pilot")} · ${esc(input.location)} · ${money(input.budget)} · ${date(data.created)}</small>
    <h1>${esc(s.title)}</h1><p>${esc(s.summary)}</p></div>
    <div class="jump interactive">${sections.map((name,i)=>`<button data-jump="${i}">${name}</button>`).join("")}</div>
    <div class="list"><div class="note">${input.mode==="Quick"?"Quick mode uses AI for the title, summary, customers, value, channels and risk. Other passages use templates. ":""}Working hypotheses. Check prices, targets and eligibility with buyers and official sources. Numbered notes are retrieved references, not verification of every suggestion.</div>${body}</div></div>
    <div id="editPane" hidden></div><div id="chatPane" hidden></div><div id="deck" hidden></div>`;
  panel.querySelectorAll("[data-jump]").forEach(b=>b.onclick=()=>{
    const el=panel.querySelectorAll(".report-section")[Number(b.dataset.jump)];
    el.open=true;el.scrollIntoView();
  });
  $("#edit").onclick=()=>{fill(input);location.hash="create";};
  $("#calculator").oninput=()=>$("#calcStatus").textContent="Recalculate to preview changes. Save a version to update the report.";
  $("#calculator").onsubmit=async e=>{
    e.preventDefault();
    const params=Object.fromEntries(new FormData(e.target));
    for(const key in params)if(key!=="unit")params[key]=Number(params[key]);
    try{
      if(e.submitter?.value==="save")return await saveVersion(data,{assumptions:params});
      const result=await post("plans/"+data.id+"/forecast",params);
      if(plan!==data)return;
      $("#figures").innerHTML=financialView(result.finance,result.assessment,params,input.budget);
      $("#calcStatus").textContent="Preview only. Save the scenario to update all sections and exports.";
    }catch(err){notice("Check your assumptions",err.message);}
  };
  $("#revise").onclick=()=>editor(data);
  $("#ask").onclick=()=>chat(data);
  $("#slides").onclick=()=>deck(data);
  $("#print").onclick=()=>printReport(data);
  $("#download").onclick=()=>markdown(data);
  $("#json").onclick=()=>downloadText("blueprint-"+data.id.slice(0,8)+".json",JSON.stringify({...data,assumptions:data.illustrative?null:a},null,2),"application/json");
}

async function saveVersion(data,change){
  const result=await post("plans/"+data.id+"/versions",change);
  if(plan===data)location.hash="report/"+result.id;
}
function editor(data){
  const panel=$("#editPane");
  if(!panel.innerHTML){
    panel.className="editor panel card";
    panel.innerHTML=`<h2>Edit report</h2><p>Choose a passage, edit it or ask Granite for a new draft. Change prices and targets in Financials. Saving creates a separate version.</p>
    <label>Passage<select id="passage">${Object.keys(labels).filter(k=>!locked.has(k)).map(k=>`<option value="${k}">${labels[k]}</option>`).join("")}</select></label>
    <label>Text<textarea maxlength="1600" id="passageText"></textarea></label>
    <div class="actions"><button class="secondary" id="rewrite">Regenerate passage</button><button class="primary" id="saveEdit">Save new version</button>
    <button class="secondary" id="dismissEdit">Close</button></div><p role="status" id="revisionStatus"></p>`;
    const select=$("#passage"), field=$("#passageText"), pending={}, status=$("#revisionStatus");
    const fixed=key=>key==="evidence"||(key==="customers"&&!!data.input.customer)||(key==="competition"&&data.sources.some(r=>r.category==="Competitors"));
    const update=()=>{
      field.value=pending[select.value]??data.strategy[select.value]??"";
      const rewrite=panel.querySelector("#rewrite");
      rewrite.hidden=fixed(select.value);
      field.maxLength=select.value==="title"?160:1600;
    };
    select.onchange=update;update();
    field.oninput=()=>{pending[select.value]=field.value;status.textContent="Unsaved changes";};
    $("#dismissEdit").onclick=()=>{panel.hidden=true;$("#revise").focus();};
    $("#rewrite").onclick=async e=>{
      const b=e.currentTarget,k=select.value;
      b.disabled=select.disabled=field.disabled=$("#saveEdit").disabled=true;
      status.textContent="Granite is drafting a replacement…";
      try{
        const result=await post("plans/"+data.id+"/assistant",{task:"rewrite",field:k});
        pending[k]=result.answer;update();status.textContent="Review before saving.";
      }catch(err){status.textContent=err.message;}
      finally{b.disabled=select.disabled=field.disabled=false;panel.querySelector("#saveEdit").disabled=false;}
    };
    $("#saveEdit").onclick=async e=>{
      if(!Object.keys(pending).length){status.textContent="Edit a passage first.";return;}
      const b=e.currentTarget;b.disabled=true;
      try{await saveVersion(data,{changes:pending});}
      catch(err){status.textContent=err.message;}finally{b.disabled=false;}
    };
  }
  panel.hidden=false;panel.scrollIntoView();$("#passage").focus();
}

function chat(data){
  const panel=$("#chatPane");
  if(!panel.innerHTML){
    panel.className="chat card panel";
    panel.innerHTML=`<h2>Ask Granite</h2><p>Uses this saved version and its local excerpts. Verify answers and translations. This conversation lasts until you leave the report.</p>
    <div class="chat-log" aria-live="polite"></div>
    <form><label>Question<textarea required maxlength="500" placeholder="How could I reach the first paying customers?"></textarea></label>
    <div class="actions"><label>Reply language<select id="replyLang">${languageOptions}</select></label>
    <button class="primary">Ask about this plan</button><button class="secondary" type="button" id="closeChat">Close</button></div></form>
    <div class="actions"><label>Translate a passage<select id="translateKey">${Object.keys(labels).filter(k=>data.strategy[k]).map(k=>`<option value="${k}">${labels[k]}</option>`).join("")}</select></label>
    <button class="secondary" id="translate">Translate</button></div>`;
    const log=panel.querySelector(".chat-log"), field=panel.querySelector("textarea"), history=[];
    $("#closeChat").onclick=()=>{panel.hidden=true;$("#ask").focus();};
    async function send(task){
      const key=$("#translateKey").value, lang=$("#replyLang").value;
      const question=task==="translate"?"Translate "+labels[key]+" to "+lang:field.value.trim();
      if(!question)return;
      const buttons=panel.querySelectorAll("button:not(#closeChat)");
      buttons.forEach(b=>b.disabled=true);
      const item=document.createElement("div");
      item.innerHTML="<h3>"+esc(question)+"</h3><p>Thinking locally…</p>";log.append(item);
      item.scrollIntoView({block:"nearest"});
      try{
        const r=await post("plans/"+data.id+"/assistant",{task,question,field:key,language:lang,history:history.slice(-4)});
        item.querySelector("p").textContent=r.answer;
        if(task==="chat"){history.push("Founder: "+question,"Granite: "+r.answer);field.value="";}
      }catch(err){item.querySelector("p").textContent=err.message;}
      finally{buttons.forEach(b=>b.disabled=false);item.scrollIntoView({block:"nearest"});}
    }
    panel.querySelector("form").onsubmit=e=>{e.preventDefault();send("chat");};
    $("#translate").onclick=()=>send("translate");
  }
  panel.hidden=false;panel.scrollIntoView();panel.querySelector("textarea").focus();
}

function markdown(data){
  const s=data.strategy;
  const safe=v=>String(v).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replace(/([\\\[\]*_`#|])/g,"\\$1");
  const {input,assumptions:a,finance:f}=data;
  let out=`# ${safe(s.title)}\n\n${safe(input.location)} · ${input.stage} · ${money(input.budget)}\n\n${safe(s.summary)}\n\nWorking hypotheses. Verify all assumptions.\n\n## Original idea\n\n${safe(input.idea)}\n\n`;
  for(const [name,keys] of Object.entries({"Business model":canvasKeys,Market:["demand","competition","test"],Roadmap:[...milestones,"risk"],SWOT:swot,Outreach:["outreach"],Research:["evidence"]})){
    out+="## "+name+"\n\n";
    for(const k of keys)if(s[k])out+="### "+labels[k]+"\n\n"+safe(s[k])+"\n\n";
  }
  out+="## 90-day budget\n\n";
  for(const [k,v] of Object.entries(data.budget.items))out+="- "+safe(k)+" — "+money(v)+"\n";
  out+="\n## Illustrative financial model\n\n";
  for(const [k,v] of Object.entries(a))out+="- "+assumptionsLabels[k]+" — "+safe(v)+"\n";
  out+=`\nMonthly break-even — ${f.breakeven??"unreachable"} units. Readiness — ${data.assessment.score}/100.\n`;
  for(const [name,r] of Object.entries(f.scenarios)){
    out+=`\n### ${name}\n\n| Month | Sales | Expenses | Closing cash |\n|---|---|---|---|\n`;
    for(const row of r.rows)out+=`| ${row.month} | ${money(row.revenue)} | ${money(row.expenses)} | ${money(row.cash)} |\n`;
  }
  out+="\n## References\n\n";
  for(const r of data.sources)out+=`- ${safe(r.title)} ${r.page?safe(r.page):""} ${r.url||""} — ${safe(r.body)}\n`;
  downloadText("blueprint-"+data.id.slice(0,8)+".md",out,"text/markdown;charset=utf-8");
}

function printReport(data){
  const closed=[...document.querySelectorAll("#output details:not([open])")];
  const figures=$("#figures"), preview=figures.innerHTML;
  figures.innerHTML=financialView(data.finance,data.assessment,data.assumptions,data.input.budget);
  closed.forEach(el=>el.open=true);
  window.addEventListener("afterprint",()=>{closed.forEach(el=>el.open=false);figures.innerHTML=preview;},{once:true});
  window.print();
}

function deck(data){
  const panel=$("#deck"), s=data.strategy;
  const slides=[
    [s.title,s.summary,data.input.location+" · "+data.input.stage],
    ["First customers",s.customers,s.demand],["Our offer",s.value,s.channels],
    ["Alternatives",s.competition,s.test],["Revenue",s.revenue,s.costs],
    ["Economics",money(data.input.budget)+" pilot budget",money(data.finance.margin)+" contribution per unit · "+(data.finance.breakeven===null?"No break-even":data.finance.breakeven+" units per month to break even")],
    ["90-day pilot",s.month1,s.month2,s.month3],["Risk & outreach",s.risk,s.outreach],
    ["Research",s.evidence,...data.sources.filter(r=>r.category==="Competitors"||r.category==="Market").map(r=>r.title+" · "+r.url)]
  ];
  const content=slides.map(([title,...lines],i)=>`<article><small>BLUEPRINT · ${i+1} / ${slides.length}</small><h2>${esc(title)}</h2>${lines.map(p=>"<p>"+esc(p)+"</p>").join("")}<small>Pilot assumptions · Verify with buyers</small></article>`).join("");
  const css="article{box-sizing:border-box;background:#14213e;color:white;padding:5%;border-radius:16px;margin:20px 0;font:18px/1.5 Segoe UI,Arial,sans-serif;overflow-wrap:anywhere}article h2{font-size:2em;margin:28px 0}article p{color:white;margin:12px 0}article small{color:#afcaff}article:nth-child(even){background:#2447c2}@media print{@page{size:landscape;margin:10mm}article{break-after:page;margin:0;border-radius:0;min-height:90vh;print-color-adjust:exact;-webkit-print-color-adjust:exact}article:last-child{break-after:auto}}";
  panel.innerHTML=`<div class="actions"><button class="primary">Download slide deck</button><button class="secondary">Back to plan</button></div>${content}`;
  panel.querySelector(".primary").onclick=()=>downloadText("pitch-"+data.id.slice(0,8)+".html",'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+esc(s.title)+'</title><style>'+css+'</style><body>'+content+'</body></html>',"text/html;charset=utf-8");
  panel.querySelector(".secondary").onclick=()=>{panel.hidden=true;$("#slides").focus();};
  panel.hidden=false;panel.scrollIntoView();
}
window.addEventListener("hashchange",route);
initDraft();check();route();
