"use strict";
// Item / SKU / Batch master UI. Server validation remains authoritative.
let catalogData=null,catalogTab="items",catalogId=null,catalogSearch="";
const catalogTabs={items:"Items",skus:"SKUs",batches:"SKU batches",terms:"Submasters"};
const catalogTitle={items:"item",skus:"SKU",batches:"batch",terms:"submaster value"};
const cf=(key,label,type="text",extra={})=>({key,label,type,...extra});
const tf=(key,label,termKind,required=false)=>cf(key,label,"term",{termKind,required});
const sf=(key,label,group,required=true)=>cf(key,label,"select",{group,required});
const nf=(key,label,extra={})=>cf(key,label,"number",extra);
const bf=(key,label,def=false)=>cf(key,label,"bool",{def});
const moneyf=(key,label,required=false)=>cf(key,label,"money",{required});
const catalogFields={
 terms:[["Master value",[sf("kind","Type","term_types"),cf("name","Value","text",{required:true,max:100})]]],
 items:[
 ["Identity",[cf("code","Item code","text",{required:true,max:32,immutable:true}),cf("name","Item name","text",{required:true,max:100}),cf("alias","Alias"),sf("base_uom","Full / base UOM","base_units"),sf("disperse_uom","Disperse UOM","units"),bf("active","Active",true)]],
 ["Classification",[tf("category","Category","CATEGORY",true),tf("subcategory","Subcategory","SUBCATEGORY"),tf("classification","Classification","CLASSIFICATION"),tf("sales_category","Sales category","SALES_CATEGORY"),tf("grade","Grade","GRADE"),tf("item_type","Item type","ITEM_TYPE")]],
 ["Reference details",[cf("hsn","HSN reference","text",{max:12}),cf("commodity","Commodity"),cf("iso_reference","ISO reference"),cf("hsn_description","HSN description","text",{max:250}),cf("text_reference","Text reference","text",{max:150}),cf("note","Note","text",{max:500}),nf("reorder_level","Reorder level (base UOM)",{def:"0",step:"0.001",required:true})]]
 ],
 skus:[
 ["Identity",[cf("sku","SKU code","text",{required:true,max:32,immutable:true}),cf("name","SKU name","text",{required:true,max:100}),sf("item","Parent item","items"),tf("pack","Pack","PACK"),tf("manufacturer","Manufacturer","MANUFACTURER"),tf("brand","Brand","BRAND"),tf("sub_brand","Sub-brand","SUB_BRAND"),cf("print_name","Document print name"),cf("description","Description","text",{max:500}),cf("legacy_code","Legacy ERP code","text",{max:40}),cf("barcode","Barcode","text",{max:64}),bf("active","Active",true)]],
 ["Units and shelf life",[sf("uom","Full SKU unit","base_units"),sf("retail_uom","Retail unit","units"),nf("item_ratio","Base item units per full SKU",{def:"1",step:"0.000001",required:true,min:"0.000001"}),nf("retail_ratio","Retail units per full SKU",{def:"1",step:"0.000001",required:true,min:"0.000001"}),nf("expiry_days","Shelf life (days)",{min:1}),nf("old_days","Days to declare old",{min:1}),nf("reverify_days","QC reverification days",{min:1}),nf("weight_grams","Weight (grams)",{min:1}),cf("rack","Rack/location reference"),cf("ingredients","Ingredients text","text",{max:1000})]],
 ["Sales references (INR)",[moneyf("unit_price","MRP 1 / pilot unit price",true),moneyf("mrp2","MRP 2"),moneyf("mrp3","MRP 3"),moneyf("employee_mrp","Employee MRP"),moneyf("base_rate","Base rate"),moneyf("factory_price","Factory price"),moneyf("min_sales_gross","Minimum gross"),bf("sample_only","Sample only"),bf("price_list_active","Active in price list",true),bf("omit_bill_print","Omit in bill printing (reference)"),bf("allow_zero_rate","Zero rate allowed (reference)")]]
 ],
 batches:[["Batch registration",[sf("sku","SKU","skus"),cf("manufactured_on","Actual manufacture date","date",{required:true}),cf("max_sales_on","Maximum sales date (optional)","date"),bf("allow_loose_sales","Allow loose sales (reference)"),cf("note","Note","text",{max:250})]]]
};
function catalogKey(r){return catalogTab==="items"?r.code:catalogTab==="skus"?r.sku:String(r.id)}
function catalogTermName(id){return catalogData.terms.find(t=>String(t.id)===String(id))?.name||"—"}
function catalogItemName(id){return catalogData.items.find(t=>t.code===id)?.name||id}
function catalogSkuName(id){return catalogData.skus.find(t=>t.sku===id)?.name||id}
function catalogChoices(f,val){
 if(f.type==="term")return catalogData.terms.filter(t=>t.kind===f.termKind&&(t.active||String(t.id)===String(val))).map(t=>[t.id,t.name]);
 if(f.group==="base_units")return catalogData.choices.units.filter(([code])=>code!=="G");
 if(f.group==="items")return catalogData.items.filter(i=>i.active||i.code===val).map(i=>[i.code,i.code+" · "+i.name]);
 if(f.group==="skus")return catalogData.skus.filter(i=>i.active).map(i=>[i.sku,i.sku+" · "+i.name]);
 return catalogData.choices[f.group]||[];
}
function catalogControl(f,r){
 let val=r[f.key]??r[f.key+"_id"]??f.def??"";
 if(f.type==="money"&&val!=="")val=(Number(val)/100).toFixed(2);
 let locked=!!catalogId&&(f.immutable||catalogTab==="items"&&f.key==="base_uom"||catalogTab==="skus"&&["item","uom"].includes(f.key));
 let attr=(f.required?" required":"")+(locked?(f.type==="select"||f.type==="term"?" disabled":" readonly"):"");
 let control;
 if(f.type==="select"||f.type==="term"){
  const placeholder=f.type==="term"||["items","skus"].includes(f.group)?'<option value="">'+(f.required?"Select…":"— Not specified —")+'</option>':"";
  control='<select name="'+f.key+'"'+attr+'>'+placeholder+catalogChoices(f,val).map(([v,label])=>'<option value="'+h(v)+'" '+(String(v)===String(val)?"selected":"")+'>'+h(label)+'</option>').join("")+'</select>';
 }else if(f.type==="bool"){
  control='<select name="'+f.key+'"><option value="true" '+(val===true?"selected":"")+'>Yes</option><option value="false" '+(val!==true?"selected":"")+'>No</option></select>';
 }else if(f.type==="number"||f.type==="money"){
  control='<input name="'+f.key+'" type="number" min="'+h(f.min??(f.required&&f.type==="money"?"0.01":"0"))+'" step="'+h(f.step??(f.type==="money"?"0.01":"1"))+'" value="'+h(val)+'"'+attr+'>';
 }else control='<input name="'+f.key+'" type="'+(f.type==="date"?"date":"text")+'" maxlength="'+(f.max||100)+'" value="'+h(val)+'"'+attr+'>';
 return '<label>'+h(f.label)+control+'</label>';
}
function catalogForm(){
 const record=catalogData[catalogTab].find(r=>catalogKey(r)===catalogId)||{};
 return '<div class="panel-head"><div><h2>'+(catalogId?"Edit ":"New ")+catalogTitle[catalogTab]+'</h2><p>'+h(catalogTab==="batches"?"Dates and inherited prices are saved as an immutable reference.":catalogTab==="terms"?"Add a reusable classification or packaging value.":"Manage catalog attributes; no stock is posted.")+'</p></div>'+(catalogId?'<button type="button" class="secondary" data-cat-new>Cancel</button>':"")+'</div>'+
 '<form id="catalog-form" class="stack">'+catalogFields[catalogTab].map(([section,fields])=>'<fieldset class="catalog-set"><legend>'+h(section)+'</legend><div class="org-fields">'+fields.map(f=>catalogControl(f,record)).join("")+'</div></fieldset>').join("")+
 '<button class="primary">'+(catalogId?"Save changes":catalogTab==="batches"?"Register batch":"Create "+catalogTitle[catalogTab])+'</button></form>';
}
function catalogTable(){
 const rows=catalogData[catalogTab], search=catalogSearch.trim().toLowerCase();
 const filtered=rows.filter(r=>(Object.values(r).join(" ")+" "+(r.item_id?catalogItemName(r.item_id):"")+" "+(r.product_id?catalogSkuName(r.product_id):"")+" "+(r.category_id?catalogTermName(r.category_id):"")).toLowerCase().includes(search));
 const fmtDate=d=>d?h(d.split("-").reverse().join("/")):"—";
 const active=r=>'<span class="pill '+(r.active?"":"warn")+'">'+(r.active?"Active":"Archived")+'</span>';
 const edit=r=>'<button type="button" class="secondary" data-cat-edit="'+h(catalogKey(r))+'">Edit</button>';
 let cols,list;
 if(catalogTab==="items"){
  cols=["Item","Category","Base unit","SKUs","Status","Action"];
  list=filtered.map(r=>['<strong>'+h(r.code)+'</strong><small class="org-sub">'+h(r.name)+'</small>',h(catalogTermName(r.category_id)),h(r.base_uom),catalogData.skus.filter(s=>s.item_id===r.code).length,active(r),edit(r)]);
 }else if(catalogTab==="skus"){
  cols=["SKU","Item","UOM","MRP 1","Shelf life","Mode","Status","Action"];
  list=filtered.map(r=>['<strong>'+h(r.sku)+'</strong><small class="org-sub">'+h(r.name)+'</small>',h(catalogItemName(r.item_id)),h(r.uom),rs(r.unit_price),r.expiry_days==null?"—":h(r.expiry_days+" days"),'<span class="pill '+(r.pilot_enabled?"":"warn")+'">'+(r.pilot_enabled?"Practice POS":"Reference only")+'</span>',active(r),edit(r)]);
 }else if(catalogTab==="batches"){
  cols=["Batch code","SKU","Manufactured","Expiry","Old from","Sell through","MRP 1","Status"];
  list=filtered.map(r=>['<strong>'+h(r.code)+'</strong>',h(r.product_id),fmtDate(r.manufactured_on),fmtDate(r.expires_on),fmtDate(r.old_on),fmtDate(r.max_sales_on),rs(r.mrp1),'<span class="pill warn">Reference only</span>']);
 }else{
  cols=["Type","Value"];list=filtered.map(r=>[h(r.kind.replaceAll("_"," ")),h(r.name)]);
 }
 return '<p class="org-count">'+list.length+' of '+rows.length+' records</p>'+dataRows(cols,list);
}
function catalogDraw(){
 const metrics=[["Items",catalogData.items.length,"Item master records"],["SKUs",catalogData.skus.length,catalogData.skus.filter(s=>s.pilot_enabled).length+" enabled in practice POS"],["SKU batches",catalogData.batches.length,"Manufacturing references only"],["Submasters",catalogData.terms.length,"Reusable classification values"]];
 $("content").innerHTML=head("Item & SKU master","Manage product hierarchy, units, classifications and manufacturing batches.")+
 '<div class="metrics catalog-metrics">'+metrics.map(([l,v,t])=>'<div class="metric"><span>'+h(l)+'</span><strong>'+n(v,0)+'</strong><small>'+h(t)+'</small></div>').join("")+'</div>'+
 '<div class="callout"><strong>Master data only.</strong> New SKU and batch records are not stock balances. Existing practice POS uses its original branch-level ledger. Use Submasters first to add new classifications.</div>'+
 '<div class="org-tabs" role="group" aria-label="Catalog types">'+Object.entries(catalogTabs).map(([k,v])=>'<button class="secondary '+(k===catalogTab?"org-selected":"")+'" aria-pressed="'+(k===catalogTab)+'" data-cat-tab="'+k+'">'+h(v)+'</button>').join("")+'</div>'+
 '<div class="org-grid"><section class="panel" id="catalog-form-panel">'+catalogForm()+'</section><section class="panel"><div class="panel-head"><div><h2>'+h(catalogTabs[catalogTab])+'</h2><p>Review saved records and filter by code or description.</p></div><button class="secondary" data-cat-new>+ New '+h(catalogTitle[catalogTab])+'</button></div><input id="catalog-search" aria-label="Search catalog" placeholder="Search catalog…" value="'+h(catalogSearch)+'"><div id="catalog-records">'+catalogTable()+'</div></section></div>';
}
async function renderCatalog(){
 const fresh=await api("/api/catalog");if(page!=="catalog")return;catalogData=fresh;catalogDraw();
}
document.addEventListener("click",e=>{
 const b=e.target.closest("[data-cat-tab],[data-cat-new],[data-cat-edit]");if(!b||busy||page!=="catalog")return;
 if(b.dataset.catTab){catalogTab=b.dataset.catTab;catalogId=null;catalogSearch="";catalogDraw();}
 else{catalogId=b.dataset.catEdit??null;$("catalog-form-panel").innerHTML=catalogForm();$("catalog-form-panel").scrollIntoView({block:"nearest"});}
});
document.addEventListener("input",e=>{if(e.target.id==="catalog-search"){catalogSearch=e.target.value;$("catalog-records").innerHTML=catalogTable();}});
document.addEventListener("submit",async e=>{
 if(e.target.id!=="catalog-form")return;e.preventDefault();if(busy)return;
 const form=e.target,data={};
 for(const [,fields] of catalogFields[catalogTab])for(const field of fields){
  const elem=form.elements.namedItem(field.key),value=elem.value;
  data[field.key]=field.type==="bool"?value==="true":(["term","number","money","date"].includes(field.type)&&value===""?null:value);
 }
 busy=true;let button=form.querySelector("button");button.disabled=true;
 try{
  let result=await api("/api/catalog/"+catalogTab+(catalogId?"/"+encodeURIComponent(catalogId):""),data);
  catalogId=null;await refresh();shell();await render();toast(result.code?"Batch registered: "+result.code:"Catalog record saved.");
 }catch(err){toast(err.message,true);button.disabled=false;}
 finally{busy=false;}
});
