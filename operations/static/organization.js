"use strict";
// Organization master UI: separate from point-of-sale state; all persistence through DRF.
let orgData=null,orgTab="companies",orgId=null,orgSearch="",orgStatus="all",orgParent="";
const orgTabs={companies:"Companies",branches:"Branches",stores:"Physical stores"};
const orgSingular={companies:"company",branches:"branch",stores:"store"};
const orgFields={
 companies:[["code","Company code",16],["name","Company name",100],["legal_name","Registered legal name",150],["address","Registered address",250],["gstin","GSTIN (reference)",20],["tan","TAN (reference)",20]],
 branches:[["code","Branch code",16],["name","Branch name",100],["company","Company","companies"],["branch_type","Branch type","branch_type"],["ownership","Ownership","ownership"],["zone","Zone / region",80],["division","Division",80],["dispatch_priority","Dispatch priority","number"],["city","City",100],["address","Address",250],["contact","Contact (office)",100],["gstin","GSTIN (reference)",20],["fssai","FSSAI (reference)",20]],
 stores:[["code","Store code",16],["name","Store name",100],["branch","Parent branch","branches"],["store_type","Store type","store_type"],["location","Physical location",150]]
};
function orgKey(row){return orgTab==="stores"?String(row.id):row.code}
function orgOptions(type,value,editing){
 const all=type==="companies"||type==="branches";
 const list=all?orgData[type].filter(r=>r.active||r.code===value).map(r=>[r.code,r.code+" · "+r.name]):orgData.choices[type];
 return (all?'<option value="">Select '+(type==="companies"?"company":"branch")+'</option>':"")+list.map(([v,l])=>'<option value="'+h(v)+'" '+(String(v)===String(value)?"selected":"")+'>'+h(l)+'</option>').join("");
}
function orgLabel(type,value){return orgData.choices[type]?.find(c=>c[0]===value)?.[1]||value}
function orgName(type,code){return orgData[type].find(r=>r.code===code)?.name||code}
function orgForm(){
 let record=orgData[orgTab].find(r=>orgKey(r)===orgId)||{},editing=!!orgId;
 const fields=orgFields[orgTab].map(([id,label,type])=>{
  let val=record[id]??record[id+"_id"]??(id==="dispatch_priority"?0:"");
  let locked=editing&&["code","company","branch"].includes(id);
  if(id==="branch_type"&&record.pilot_enabled)locked=true;
  let required=["code","name","company","branch","branch_type","ownership","store_type"].includes(id);
  let control=typeof type==="string"&&type!=="number"
   ?'<select name="'+id+'" '+(locked?"disabled":"")+' '+(required?"required":"")+'>'+orgOptions(type,val,editing)+'</select>'
   :'<input name="'+id+'" value="'+h(val)+'" '+(locked?"readonly":"")+' '+(required?"required":"")+' '+(type==="number"?'type="number" min="0" max="99999" step="1"':'maxlength="'+type+'"')+' '+(id==="code"?'title="1–16 letters, digits, hyphens or underscores"':'')+'>';
  return '<label>'+h(label)+control+'</label>';
 }).join("");
 return '<div class="panel-head"><div><h2>'+(editing?"Edit ":"New ")+orgSingular[orgTab]+'</h2><p>'+(editing?"Codes and parent links are locked.":"Register a reference record.")+'</p></div>'+(editing?'<button type="button" class="secondary" data-org-new>Cancel</button>':"")+'</div><form id="org-form" class="stack"><div class="org-fields">'+fields+'</div><label>Status<select name="active" '+(record.pilot_enabled?"disabled":"")+'><option value="true" '+(record.active!==false?"selected":"")+'>Active</option><option value="false" '+(record.active===false?"selected":"")+'>Archived</option></select></label><button class="primary">'+(editing?"Save changes":"Create "+orgSingular[orgTab])+'</button></form>';
}
function orgTable(){
 const raw=orgData[orgTab];
 let list=raw.filter(r=>(orgStatus==="all"||(orgStatus==="active"&&r.active)||(orgStatus==="archived"&&!r.active))&&(!orgParent||orgParent===(orgTab==="branches"?r.company_id:r.branch_id))&&Object.values(r).join(" ").toLowerCase().includes(orgSearch.toLowerCase()));
 let cols=orgTab==="companies"?["Code / company","Legal name","Status","Action"]:orgTab==="branches"?["Code / branch","Company","Type","City","Operations","Status","Action"]:["Code / store","Branch","Type","Location","Status","Action"];
 const rows=list.map(r=>{
   let first='<strong>'+h(r.code)+'</strong><small class="org-sub">'+h(r.name)+'</small>';
   let status='<span class="pill '+(r.active?"":"warn")+'">'+(r.active?"Active":"Archived")+'</span>';
   let middle=orgTab==="companies"?[h(r.legal_name||"—")]:orgTab==="branches"?[h(orgName("companies",r.company_id)),h(orgLabel("branch_type",r.branch_type)),h(r.city||"—"),'<span class="pill '+(r.pilot_enabled?"":"warn")+'">'+(r.pilot_enabled?"Pilot enabled":"Reference only")+'</span>']:[h(orgName("branches",r.branch_id)),h(orgLabel("store_type",r.store_type)),h(r.location||"—")];
   return [first,...middle,status,'<button type="button" class="secondary" data-org-edit="'+h(orgKey(r))+'">Edit</button>'];
 });
 return '<p class="org-count">'+list.length+' of '+raw.length+' records</p>'+dataRows(cols,rows);
}
function orgDraw(){
 let counts=["companies","branches","stores"].map(k=>'<div class="metric"><span>'+orgTabs[k]+'</span><strong>'+orgData[k].filter(r=>r.active).length+'</strong><small>'+orgData[k].length+' total records</small></div>').join("");
 let parentKind=orgTab==="branches"?"companies":orgTab==="stores"?"branches":"";
 let parent=parentKind?'<select id="org-parent" aria-label="Filter parent"><option value="">All '+parentKind+'</option>'+orgData[parentKind].map(r=>'<option value="'+h(r.code)+'" '+(orgParent===r.code?"selected":"")+'>'+h(r.name)+'</option>').join("")+'</select>':"";
 $("content").innerHTML=head("Organization master","Manage the company → branch → physical store hierarchy.")+
 '<div class="metrics">'+counts+'</div><div class="callout"><strong>Reference data only.</strong> Existing pilot shops retain their branch-level inventory. New branches and all physical stores cannot post transactions yet. Tax IDs are not validated against government records.</div>'+
 '<div class="org-tabs" role="group" aria-label="Master types">'+Object.entries(orgTabs).map(([k,v])=>'<button class="secondary '+(orgTab===k?"org-selected":"")+'" aria-pressed="'+(orgTab===k)+'" data-org-tab="'+k+'">'+v+'</button>').join("")+'</div>'+
 '<div class="org-grid"><section class="panel" id="org-form-panel">'+orgForm()+'</section><section class="panel"><div class="panel-head"><div><h2>'+orgTabs[orgTab]+'</h2><p>Search, review or edit registered master records.</p></div><button class="secondary" data-org-new>+ New '+orgSingular[orgTab]+'</button></div><div class="org-toolbar"><input id="org-search" aria-label="Search records" placeholder="Search code, name or details…" value="'+h(orgSearch)+'"><select id="org-status" aria-label="Filter status"><option value="all">All statuses</option><option value="active" '+(orgStatus==="active"?"selected":"")+'>Active</option><option value="archived" '+(orgStatus==="archived"?"selected":"")+'>Archived</option></select>'+parent+'</div><div id="org-records">'+orgTable()+'</div></section></div>';
}
async function renderOrganization(){
 const fresh=await api("/api/organization");
 if(page!=="organization")return;orgData=fresh;orgDraw();
}
document.addEventListener("click",e=>{
 let b=e.target.closest("[data-org-tab],[data-org-new],[data-org-edit]");
 if(!b||page!=="organization"||busy)return;
 if(b.dataset.orgTab){orgTab=b.dataset.orgTab;orgId=null;orgSearch="";orgStatus="all";orgParent="";orgDraw();}
 else if(b.dataset.orgEdit!==undefined){orgId=b.dataset.orgEdit;$("org-form-panel").innerHTML=orgForm();$("org-form-panel").scrollIntoView({block:"nearest"});}
 else{orgId=null;$("org-form-panel").innerHTML=orgForm();$("org-form")?.querySelector("input")?.focus();}
});
document.addEventListener("input",e=>{if(e.target.id==="org-search"){orgSearch=e.target.value;$("org-records").innerHTML=orgTable();}});
document.addEventListener("change",e=>{
 if(e.target.id==="org-status"){orgStatus=e.target.value;$("org-records").innerHTML=orgTable();}
 if(e.target.id==="org-parent"){orgParent=e.target.value;$("org-records").innerHTML=orgTable();}
});
document.addEventListener("submit",async e=>{
 if(e.target.id!=="org-form")return;e.preventDefault();if(busy)return;
 const form=e.target;
 // disabled parent inputs are intentionally included; server verifies immutability.
 const data=Object.fromEntries([...form.elements].filter(el=>el.name).map(el=>[el.name,el.value]));
 data.active=data.active==="true";
 const button=form.querySelector("button[type=submit],button:not([type])");
 busy=true;if(button)button.disabled=true;
 try{
  await api("/api/organization/"+orgTab+(orgId?"/"+encodeURIComponent(orgId):""),data);
  orgId=null;await refresh();shell();await render();toast("Organization record saved.");
 }catch(err){toast(err.message,true);if(button)button.disabled=false;}
 finally{busy=false;}
});
