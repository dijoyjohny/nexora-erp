"use strict";
// The management report reads one server-side snapshot. Never mixes PCS and KG.
let reportOwner=null,reportFilter=null,reportData=null,reportTab="sales",reportRequest=0,reportLoading=false;
function reportQuery(){return new URLSearchParams(reportFilter).toString()}
function reportMetric(label,value,detail){return '<div class="metric report-metric"><span>'+h(label)+'</span><strong>'+h(value)+'</strong><small>'+h(detail)+'</small></div>'}
function reportHeader(){
 const options=(user.role==="ADMIN"?'<option value="all">All pilot shops</option>':"")+state.branches.map(b=>'<option value="'+h(b.code)+'" '+(reportFilter.branch===b.code?"selected":"")+'>'+h(b.name)+'</option>').join("");
 return '<form id="report-filter" class="report-filters"><label>Shop<select id="report-branch">'+options+'</select></label><label>From<input type="date" id="report-start" value="'+h(reportFilter.start)+'" max="'+h(state.day)+'" required></label><label>To<input type="date" id="report-end" value="'+h(reportFilter.end)+'" max="'+h(state.day)+'" required></label><button class="primary">Apply & refresh</button><button class="secondary" type="button" data-report-today>Today</button></form>';
}
function reportBars(data,max){
 return data.map(r=>'<div class="report-bar"><div><strong>'+h(r.name)+'</strong><b>'+rs(r.sales)+'</b></div><div class="report-track"><span style="width:'+Math.min(100,Math.max(0,r.sales/max*100))+'%"></span></div><small>'+n(r.receipts,0)+' posted receipts</small></div>').join("")||'<div class="empty">No shops in scope.</div>';
}
function reportTrend(data){
 const last=data.slice(-14),max=Math.max(1,...last.map(r=>r.sales));
 return '<div class="report-trend">'+last.map(r=>'<div class="report-trend-col" title="'+h(r.date+" · "+rs(r.sales))+'"><div class="report-trend-track"><span style="height:'+Math.max(0,r.sales/max*100)+'%"></span></div><small>'+h(r.date.slice(5))+'</small></div>').join("")+'</div><p class="muted">Last '+last.length+' dates in selected range. Hover a bar for the exact recorded amount.</p>';
}
function reportExport(kind){return '<a class="secondary" href="/api/statement.csv?'+h(reportQuery())+'&amp;kind='+h(kind)+'">Export CSV</a>'}
function reportDetails(r){
 if(reportTab==="stock"){
  return panelTable("Inventory statement","Quantities by individual SKU and unit. Opening additions and other movements shown separately.",["Shop","SKU / product","UOM","Opening","New opening","Receipt","Transfer in","Sold","Transfer out","Restocked","Other","Closing","Current"],r.inventory.map(x=>[h(x.branch),'<strong>'+h(x.sku)+'</strong><small class="org-sub">'+h(x.name)+'</small>',h(x.uom),units(x.opening),units(x.opening_added),units(x.received),units(x.transfer_in),units(x.sold),units(x.transfer_out),units(x.restocked),units(x.other),'<b>'+units(x.closing)+'</b>',units(x.current)]),reportExport("stock"));
 }
 if(reportTab==="items")return panelTable("Product performance","Currently posted sale lines · quantity shown in its original UOM.",["SKU","Product","Quantity","UOM","Sales value"],r.products.map(x=>[h(x.sku),h(x.name),units(x.qty),h(x.uom),rs(x.sales)]),reportExport("items"));
 if(reportTab==="receipts")return panelTable("Receipt register","Latest "+r.recent.length+" of "+r.receipt_total+" selected-date practice receipts.",["Receipt","Shop","Date","Tender","Amount","Status"],r.recent.map(x=>['<button type="button" class="secondary" data-receipt="'+x.id+'">'+h(x.number)+'</button>',h(x.branch),h(x.day),h(x.method),rs(x.total),'<span class="pill '+(x.status==="reversed"?"warn":"")+'">'+h(x.status)+'</span>']));
 return panelTable("Collection statement","Recorded tender labels for currently non-reversed sales; not a cashbook or bank reconciliation.",["Shop","Tender","Receipts","Sales value"],r.tenders.map(x=>[h(x.branch),h(x.method),n(x.receipts,0),rs(x.sales)]),reportExport("sales"));
}
function drawReport(){
 const r=reportData,t=r.totals,max=Math.max(1,...r.branches.map(x=>x.sales)),when=new Date(r.generated_at).toLocaleString("en-IN",{timeZone:"Asia/Kolkata"});
 const chosen=r.scope==="all"?"All pilot shops":r.branches[0]?.name||r.scope;
 const tenderMap={CASH:0,UPI:0,CARD:0};r.tenders.forEach(x=>tenderMap[x.method]=(tenderMap[x.method]||0)+x.sales);
 $("content").innerHTML=head(user.role==="ADMIN"?"Executive control centre":"Shop statements",chosen+" · "+r.start+" to "+r.end,'<span class="pill">TRAINING ONLY</span>')+
 '<div class="panel report-filter-panel">'+reportHeader()+'<p class="muted" style="margin-top:8px">Snapshot '+h(when)+' IST · auto-refresh every 12 seconds while this page is visible.</p></div>'+
 '<div class="metrics report-metrics">'+reportMetric("Reported sales",rs(t.sales),"Currently non-reversed receipts")+reportMetric("Posted receipts",n(t.receipts,0),"Selected dates")+reportMetric("Average receipt",rs(t.receipts?Math.floor(t.sales/t.receipts):0),"Reported sales / posted receipts")+reportMetric("Reversed receipts",n(t.reversed,0),rs(t.reversed_value)+" original recorded value")+'</div>'+
 '<div class="grid2"><section class="panel"><div class="panel-head"><div><h2>Shop contribution</h2><p>Sales from the authorized scope</p></div></div>'+reportBars(r.branches,max)+'</section><section class="panel"><div class="panel-head"><div><h2>Daily sales trend</h2><p>Posted receipt amounts</p></div></div>'+reportTrend(r.daily)+'</section></div>'+
 '<div class="grid2"><section class="panel"><div class="panel-head"><div><h2>Payment methods</h2><p>Recorded tender, not confirmed settlements</p></div></div>'+Object.entries(tenderMap).map(([k,v])=>'<div class="report-bar"><div><strong>'+h(k)+'</strong><b>'+rs(v)+'</b></div><div class="report-track"><span style="width:'+Math.max(0,t.sales?v/t.sales*100:0)+'%"></span></div></div>').join("")+'</section><section class="panel report-insights"><div class="panel-head"><div><h2>NEXORA analytical report</h2><p>Automated, evidence-based rules · no external LLM</p></div></div>'+r.insights.map(x=>'<article><strong>'+h(x.heading)+'</strong><p>'+h(x.text)+'</p></article>').join("")+'</section></div>'+
 '<div class="org-tabs" role="group" aria-label="Statements">'+Object.entries({sales:"Collections",items:"Product sales",receipts:"Receipts",stock:"Inventory statement"}).map(([k,v])=>'<button class="secondary '+(k===reportTab?"org-selected":"")+'" data-report-tab="'+k+'" aria-pressed="'+(k===reportTab)+'">'+h(v)+'</button>').join("")+'</div><div id="report-details">'+reportDetails(r)+'</div>'+
 '<div class="callout"><strong>Practice statements only.</strong> Reversed receipts are excluded from reported sales; no payment has actually been processed or refunded. Financial journals, actual expense accounting, GST and profit statements are not implemented.</div>';
}
async function renderReports(){
 if(reportOwner!==user.username){reportFilter=null;reportData=null;reportTab="sales";reportOwner=user.username;}
 if(!reportFilter||user.role!=="ADMIN"&&reportFilter.branch!==user.branch)reportFilter={branch:user.role==="ADMIN"?"all":user.branch,start:state.day,end:state.day};
 const cur=++reportRequest;reportLoading=true;
 try{let fresh=await api("/api/management-report?"+reportQuery());if(cur!==reportRequest||page!=="reports")return;reportData=fresh;drawReport();}
 finally{if(cur===reportRequest)reportLoading=false;}
}
document.addEventListener("submit",async e=>{
 if(e.target.id!=="report-filter")return;e.preventDefault();
 reportFilter={branch:$("report-branch").value,start:$("report-start").value,end:$("report-end").value};
 try{await renderReports();}catch(err){toast(err.message,true);}
});
document.addEventListener("click",async e=>{
 const button=e.target.closest("[data-report-tab],[data-report-today]");if(!button||page!=="reports")return;
 if(button.dataset.reportTab){reportTab=button.dataset.reportTab;if(reportData)$("report-details").innerHTML=reportDetails(reportData);}
 else{reportFilter={branch:user.role==="ADMIN"?"all":user.branch,start:state.day,end:state.day};try{await renderReports();}catch(err){toast(err.message,true);}}
});
setInterval(async()=>{
 if(page!=="reports"||reportLoading||busy||document.visibilityState!=="visible"||!$("report-filter"))return;
 if($("report-branch").value!==reportFilter.branch||$("report-start").value!==reportFilter.start||$("report-end").value!==reportFilter.end)return;
 try{await renderReports();}catch(err){toast(err.message,true);}
},12000);
