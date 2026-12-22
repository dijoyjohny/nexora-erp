"use strict";
const $=id=>document.getElementById(id);
const h=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const n=(x,d=3)=>Number(x).toLocaleString("en-IN",{maximumFractionDigits:d});
const rs=x=>"₹"+(Number(x)/100).toLocaleString("en-IN",{minimumFractionDigits:2,maximumFractionDigits:2});
const units=x=>n(x/1000);
let user=null,state=null,branch="B01",page="pos",cart={},filter="",category="",method="CASH",key="",busy=false,selectedReceipt=null,toastTimer;
const labels={reports:"Management reports",catalog:"Item & SKU master",organization:"Organization master",dashboard:"Branch overview",pos:"Point of sale",stock:"Inventory",products:"Pilot products",receipts:"Receipts",users:"User accounts",audit:"Audit log",planner:"Stock planner",briefing:"NEXORA insights"};
function toast(message,error=false){const t=$("toast");t.textContent=message;t.className=error?"error":"";clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.textContent="",6500);}
function csrf(){return document.cookie.split("; ").find(c=>c.startsWith("nexora_django_csrf="))?.split("=")[1]||"";}
async function api(url,body){
 const r=await fetch(url,{method:body===undefined?"GET":"POST",headers:{"X-CSRFToken":csrf(),"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body)});
 let data;try{data=await r.json()}catch{throw new Error("Unexpected server response. Check connectivity.");}
 if(!r.ok){let e=new Error(typeof data.detail==="string"?data.detail:Object.entries(data).map(([k,v])=>k+": "+(Array.isArray(v)?v.join("; "):JSON.stringify(v))).join(" | "));e.status=r.status;throw e;}return data;
}
function brand(){return '<div class="brand"><span class="brandmark">N</span><div><strong>NEXORA<span>.</span></strong><small>RETAIL ERP</small></div></div>';}
function auth(setup){
 $("app").innerHTML='<main class="login-screen"><section class="login-card">'+brand()+'<h1>'+(setup?"Set up ERP pilot":"Sign in to ERP pilot")+'</h1><p>Separate training workspace. All initial products, prices and stock are fictional.</p><form id="auth" class="stack"><label>Username<input id="username" required minlength="2" maxlength="60" autocomplete="username"></label><label>Password<input id="password" type="password" required minlength="'+(setup?12:1)+'" maxlength="200" autocomplete="'+(setup?"new-password":"current-password")+'"></label><button class="primary">'+(setup?"Create administrator":"Sign in")+'</button></form></section></main>';
}
function nav(p,icon){return '<button class="nav '+(p===page?"active":"")+'" data-page="'+p+'"><span>'+icon+'</span>'+labels[p]+'</button>';}
function shell(){
 $("app").innerHTML='<div class="shell"><aside class="sidebar">'+brand()+'<div class="workspace"><strong>Retail training pilot</strong><small>Django · PostgreSQL</small></div><div class="nav-label">OPERATIONS</div><nav>'+nav("dashboard","▦")+nav("reports","▥")+nav("pos","▤")+nav("stock","▧")+nav("receipts","◷")+(user.role==="ADMIN"?'<div class="nav-label" style="margin-top:20px">ADMINISTRATION</div>'+nav("organization","▦")+nav("catalog","▤")+nav("products","◈")+nav("users","◎")+nav("audit","≡")+nav("planner","↔")+nav("briefing","✧"):"")+'</nav><div class="bottom"><strong>'+h(user.username)+'</strong><small>'+h(user.role)+'</small><button data-action="logout">Sign out ↗</button></div></aside><main><header class="topbar"><div><span>Workspace / </span><strong id="crumb">'+h(labels[page])+'</strong></div><label class="branch-select"><span>Active branch</span><select id="branch-select">'+state.branches.map(b=>'<option value="'+h(b.code)+'" '+(b.code===branch?"selected":"")+'>'+h(b.name)+'</option>').join("")+'</select></label></header><div id="content" class="content"></div></main></div>';
}
async function refresh(){state=await api("/api/state?branch="+encodeURIComponent(branch));}
async function boot(){
 try{let s=await api("/api/session");user=s.user;if(!user){auth(s.setup);return;}branch=user.branch||"B01";cart={};key="";page=user.role==="ADMIN"?"reports":"pos";await refresh();shell();await render();}
 catch(e){$("app").innerHTML='<div class="boot">'+h(e.message)+'</div>';toast(e.message,true);}
}
function head(title,sub,actions=""){return '<div class="pagehead"><div><h1>'+h(title)+'</h1><p>'+h(sub)+'</p></div><div class="actions">'+actions+'</div></div>';}
function warn(){return '<div class="callout"><strong>Training mode.</strong> No genuine payment processing, tax invoice, or NAVYA business integration. Do not use for actual sales.</div>';}
function product(sku){return state.products.find(p=>p.sku===sku);}
function cartList(){return Object.entries(cart).map(([sku,qty])=>({p:product(sku),qty})).filter(r=>r.p&&Number(r.qty)>0);}
function calc(p,q){return Math.round(p.unit_price*Number(q));}
function total(){return cartList().reduce((sum,r)=>sum+calc(r.p,r.qty),0);}
function resetKey(){key="";}
function uuid(){return globalThis.crypto?.randomUUID?.()||Date.now()+"-"+Math.random().toString(36).slice(2)+"-"+Math.random().toString(36).slice(2);}
function dataRows(cols,rows){
 return '<div class="table-scroll"><table><thead><tr>'+cols.map(c=>'<th>'+h(c)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join("")+'</tr>').join("")+(rows.length?"":'<tr><td class="empty" colspan="'+cols.length+'">No records yet.</td></tr>')+'</tbody></table></div>';
}
function panelTable(title,sub,columns,rows,action=""){return '<section class="panel table-panel"><div class="panel-head"><div><h2>'+h(title)+'</h2><p>'+h(sub)+'</p></div>'+action+'</div>'+dataRows(columns,rows)+'</section>';}
function dashboard(){
 const stats=state.stats,tot=stats.reduce((a,b)=>a+b.sales,0),bills=stats.reduce((a,b)=>a+b.receipts,0),low=stats.reduce((a,b)=>a+b.low_stock,0),max=Math.max(1,...stats.map(s=>s.sales));
 return '<section class="hero"><span>Training operations · '+h(state.day)+'</span><h1>Retail operations overview</h1><p>Posted, non-reversed practice receipts dated today (IST).</p></section>'+warn()+
 '<div class="metrics"><div class="metric"><span>Today’s non-reversed sales</span><strong>'+rs(tot)+'</strong><small>Recorded tender only</small></div><div class="metric"><span>Today’s posted receipts</span><strong>'+n(bills,0)+'</strong><small>Practice sales only</small></div><div class="metric"><span>Low stock SKUs</span><strong>'+n(low,0)+'</strong><small>Below 5 units / kg by branch</small></div></div>'+
 '<div class="grid2"><section class="panel"><div class="panel-head"><div><h2>Branch sales comparison</h2><p>Current reporting day</p></div></div>'+stats.map(s=>'<div style="margin:16px 0"><div style="display:flex;justify-content:space-between;font-size:12px"><strong>'+h(s.name)+'</strong><b>'+rs(s.sales)+'</b></div><div style="background:#e5eee4;height:11px;border-radius:5px;margin-top:6px;overflow:hidden"><div style="height:100%;width:'+Math.max(0,s.sales/max*100)+'%;background:#228866;border-radius:5px"></div></div></div>').join("")+'</section><section class="panel"><div class="panel-head"><div><h2>Quick actions</h2></div></div><div class="stack"><button class="primary" data-page="pos">Open billing console</button><button class="secondary" data-page="stock">Review stock</button><button class="secondary" data-page="receipts">Review receipts</button></div></section></div>'+
 panelTable("Recent receipts","Active shop",["Receipt","Tender","Amount","Status"],state.sales.slice(0,10).map(r=>['<button class="secondary" data-receipt="'+r.id+'">'+h(r.number)+'</button>',h(r.method),rs(r.total),'<span class="pill '+(r.status==="reversed"?"red":"")+'">'+h(r.status)+'</span>']));
}
function productTiles(){
 let rows=state.products.filter(p=>p.active&&(!category||category===p.category)&&(p.sku+" "+p.name).toLowerCase().includes(filter.toLowerCase()));
 return rows.map(p=>'<button class="product" data-product="'+h(p.sku)+'" '+(p.qty<=0?"disabled":"")+'><span class="cat-tag">'+h(p.category)+'</span><div><div class="product-title">'+h(p.name)+'</div><small>'+h(p.sku)+' · '+h(p.uom)+'</small></div><div class="product-foot"><span class="product-price">'+rs(p.unit_price)+'</span><small>'+units(p.qty)+' in stock</small></div></button>').join("")||'<div class="empty">No matching products.</div>';
}
function cartMarkup(){
 let rows=cartList();
 return '<div class="panel-head"><div><h2>Current bill</h2><p>'+rows.length+' distinct products</p></div><button class="secondary" data-action="clear" '+(rows.length?"":"disabled")+'>Clear</button></div>'+
 '<div class="cart-items">'+(rows.length?rows.map(({p,qty})=>'<div class="cart-row"><div><strong>'+h(p.name)+'</strong><small>'+rs(p.unit_price)+' / '+h(p.uom)+'</small><button class="remove" data-remove="'+h(p.sku)+'">Remove</button></div><label class="muted"><span>Qty</span><input aria-label="Quantity for '+h(p.name)+'" data-qty="'+h(p.sku)+'" type="number" min="'+(p.uom==="PCS"?1:0.001)+'" step="'+(p.uom==="PCS"?1:0.001)+'" max="'+p.qty/1000+'" value="'+h(qty)+'"></label><div class="cart-amount">'+rs(calc(p,qty))+'</div></div>').join(""):'<div class="empty">Select a product to start a bill.</div>')+'</div>'+
 '<div class="stack"><label>Recorded payment method<select id="payment"><option '+(method==="CASH"?"selected":"")+'>CASH</option><option '+(method==="UPI"?"selected":"")+'>UPI</option><option '+(method==="CARD"?"selected":"")+'>CARD</option></select></label></div><div class="cart-total"><b>Estimated bill total</b><strong>'+rs(total())+'</strong></div><button style="width:100%" class="primary" data-action="checkout" '+(!rows.length||busy?"disabled":"")+'>Post practice receipt</button><p class="muted" style="margin-top:10px">Server validates prices, stock and quantities. Tender is a recorded label only.</p>';
}
function pos(){
 const cats=[...new Set(state.products.filter(p=>p.active).map(p=>p.category))];
 return head("Point of sale","Choose products, record the tender and post a practice receipt.",'<span class="pill warn">TRAINING ONLY</span>')+
 '<div class="pos-grid"><section class="panel"><div class="panel-head"><div><h2>Product catalog</h2><p>Search SKU or product name; click to add quantity.</p></div><span class="pill">'+state.products.filter(p=>p.active).length+' active SKUs</span></div><div class="toolbar"><input id="search" placeholder="Search product or SKU…" value="'+h(filter)+'"><select id="category"><option value="">All categories</option>'+cats.map(c=>'<option '+(category===c?"selected":"")+'>'+h(c)+'</option>').join("")+'</select></div><div id="tiles" class="product-grid">'+productTiles()+'</div></section><section class="panel cart" id="cart">'+cartMarkup()+'</section></div><div class="footer">All listed catalog values are illustrative pilot prices, not NAVYA’s approved product master.</div>';
}
function drawCart(){if($("cart"))$("cart").innerHTML=cartMarkup();}
function stockOptions(){return state.products.filter(p=>p.active).map(p=>'<option value="'+h(p.sku)+'">'+h(p.sku+" · "+p.name)+'</option>').join("");}
function branchOptions(current,skip=""){return state.branches.filter(b=>b.code!==skip).map(b=>'<option value="'+h(b.code)+'" '+(b.code===current?"selected":"")+'>'+h(b.name)+'</option>').join("");}
function stock(){
 let rows=state.products.map(p=>[h(p.sku),h(p.name),h(p.uom),'<b>'+units(p.qty)+'</b>','<span class="pill '+(p.qty<5000?"warn":"")+'">'+(p.qty<5000?"Low":"Available")+'</span>']);
 return head("Inventory","Stock balances and append-only movement history for the selected shop.")+
 (user.role==="ADMIN"?'<div class="grid2"><section class="panel"><div class="panel-head"><div><h2>Goods receipt</h2><p>Record a simulated stock delivery into this shop.</p></div></div><form id="receive-form" class="stack"><label>Product<select id="receive-sku" required>'+stockOptions()+'</select></label><label>Received quantity<input id="receive-qty" type="number" step="0.001" min="0.001" required></label><label>Delivery reference<input id="receive-ref" required placeholder="e.g. GRN-001"></label><button class="primary">Receive stock</button></form></section><section class="panel"><div class="panel-head"><div><h2>Branch transfer</h2><p>Simulates immediate arrival at the destination.</p></div></div><form id="transfer-form" class="stack"><label>Destination<select id="transfer-dest" required>'+branchOptions("",branch)+'</select></label><label>Product<select id="transfer-sku" required>'+stockOptions()+'</select></label><label>Quantity<input id="transfer-qty" type="number" min="0.001" step="0.001" required></label><label>Unique transfer reference<input id="transfer-ref" required placeholder="e.g. TR-001"></label><button class="primary">Post transfer</button></form></section></div>':"")+
 panelTable("Stock balance","Quantities by individual SKU.",["SKU","Product","UOM","On hand","Status"],rows)+
 panelTable("Stock movement ledger","Last 100 movements. Positive = received; negative = removed.",["Type","SKU","Quantity change","Reference","Operator"],state.movements.map(m=>[h(m.kind),h(m.sku),(m.qty_change>0?"+":"")+units(m.qty_change),h(m.reference),h(m.actor)]));
}
function products(){
 return head("Product master","Create or update fictional products; pricing changes affect future receipts only.")+
 '<section class="panel" style="margin-bottom:14px"><div class="panel-head"><div><h2>Product details</h2><p>New products start with zero stock in each branch.</p></div><button class="secondary" data-action="new-product">New product</button></div><form id="product-form" class="stack"><div class="field-pair"><label>SKU<input id="p-sku" required maxlength="32"></label><label>Product name<input id="p-name" required maxlength="100"></label></div><div class="field-pair"><label>Category<input id="p-category" required maxlength="100"></label><label>Unit of measure<select id="p-uom"><option>PCS</option><option>KG</option></select></label></div><div class="field-pair"><label>Unit price (INR)<input id="p-price" type="number" min=".01" step=".01" required></label><label>Active<select id="p-active"><option value="true">Yes</option><option value="false">No</option></select></label></div><button class="primary">Save product</button></form></section>'+
 panelTable("Current catalog","Select Edit to update a product.",["SKU","Name","Category","UOM","Unit price","Status","Action"],state.products.map(p=>[h(p.sku),h(p.name),h(p.category),h(p.uom),rs(p.unit_price),p.active?"Active":"Inactive",'<button class="secondary" data-edit="'+h(p.sku)+'">Edit</button>']));
}
function receipts(){
 return head("Receipt history","Practice receipts at the active shop; reversed receipts remain visible.",'<a class="secondary" href="/api/export.csv?branch='+encodeURIComponent(branch)+'">Export practice transactions</a>')+
 panelTable("Recent receipts","Last 100 records. Select a receipt to inspect details.",["Number","Receipt date","Operator","Tender","Total","Status","Action"],state.sales.map(r=>[h(r.number),h(r.sale_day),h(r.actor),h(r.method),rs(r.total),'<span class="pill '+(r.status==="reversed"?"red":"")+'">'+h(r.status)+'</span>','<button class="secondary" data-receipt="'+r.id+'">View</button>']));
}
function users(list){
 return head("Branch users","Cashiers operate only at their assigned branch.")+'<div class="grid2"><section class="panel"><form id="user-form" class="stack"><label>Username<input id="new-username" required minlength="2" maxlength="60"></label><label>Password (12+ characters)<input id="new-password" type="password" autocomplete="new-password" required minlength="12" maxlength="200"></label><label>Role<select id="new-role"><option>CASHIER</option><option>ADMIN</option></select></label><label>Cashier branch<select id="new-branch">'+branchOptions(branch)+'</select></label><button class="primary">Create account</button></form></section>'+panelTable("Authorized accounts","Training accounts only.",["Username","Role","Branch"],list.map(u=>[h(u.username),h(u.role),h(u.branch||"All")]))+'</div>';
}
function audit(){
 return head("Audit log","Recent operational events; not an accounting ledger.")+panelTable("Events","Last 100 application audit events.",["Timestamp","Operator","Action","Details"],state.audit.map(r=>[h(r.at),h(r.actor),h(r.action),h(r.details)]));
}
function showReceipt(r){
 selectedReceipt=r;$("dialog-content").innerHTML='<div class="receipt-paper"><h2>NEXORA ERP PILOT</h2><p>TRAINING RECEIPT — NOT A TAX INVOICE</p><hr><p>'+h(r.number)+' · '+h(r.sale_day)+'</p><p>'+h(r.branch)+' · '+h(r.actor)+' · '+h(r.status.toUpperCase())+'</p><hr>'+
 dataRows(["Product","Qty / UOM","Rate","Amount"],r.items.map(i=>[h(i.name),units(i.qty)+" "+h(i.uom),rs(i.unit_price),rs(i.amount)]))+'<div class="cart-total"><b>TOTAL</b><strong>'+rs(r.total)+'</strong></div><p>Recorded tender: '+h(r.method)+' · No payment processed</p>'+(r.status==="reversed"?'<p>Reversed: '+h(r.reverse_reason)+' ('+h(r.return_disposition)+')</p>':"")+'</div>'+
 '<div class="actions no-print" style="margin-top:16px"><button class="secondary" data-action="close">Close</button><button class="primary" data-action="print">Print training receipt</button>'+(user.role==="ADMIN"&&r.status==="posted"?'<button class="danger" data-action="show-reverse">Reverse entire receipt</button>':"")+'</div><div class="no-print" id="reverse-area"></div>';
 if(!$("dialog").open)$("dialog").showModal();
}
function planner(){return head("Stock allocation planner","OR-Tools CP-SAT · two-location advisory planner (B01 and B02 only); B03 is not included.")+ '<div class="grid2"><section class="panel"><form id="plan-form" class="stack"><label>Product<select id="plan-sku">'+stockOptions()+'</select></label><div class="field-pair"><label>Shop A forecast<input id="forecast-a" type="number" min="0" step=".001" value="10" required></label><label>Shop B forecast<input id="forecast-b" type="number" min="0" step=".001" value="20" required></label></div><div class="field-pair"><label>Shop A safety stock<input id="safety-a" type="number" min="0" step=".001" value="2" required></label><label>Shop B safety stock<input id="safety-b" type="number" min="0" step=".001" value="2" required></label></div><label>Maximum transfer quantity (SKU unit)<input id="plan-cap" type="number" min="0" step=".001" value="100" required></label><button class="primary">Compute optimal transfer</button></form></section><section class="panel" id="plan-output"><h2>Transfer recommendation</h2><p>Enter demand forecasts and safety stock in the SKU’s unit. The donor’s target is protected; transfers are advisory.</p></section></div>'}
function planResult(r){return '<div class="panel-head"><h2>Transfer recommendation</h2><span class="pill">'+h(r.status)+'</span></div><h1>'+units(r.a_to_b+r.b_to_a)+' '+h(r.uom)+'</h1><p>'+(r.a_to_b?'Shop A → Shop B':r.b_to_a?'Shop B → Shop A':'No transfer required or feasible')+'</p>'+dataRows(["Branch","Current","Target","After plan"],[["Shop A",units(r.before_a),units(r.target_a),units(r.after_a)],["Shop B",units(r.before_b),units(r.target_b),units(r.after_b)]])+'<p><b>Remaining shortage: </b>'+units(r.shortage_after)+' (was '+units(r.shortage_before)+')</p><div class="callout">This is a snapshot, not a committed stock update. Review it before manually posting a training transfer.</div>'}
function briefing(data){return head("NEXORA insights","Rule-based review of authorized pilot data — no LLM or predictions yet.")+'<div class="metrics"><div class="metric"><span>Posted receipts today · all branches</span><strong>'+n(data.posted_receipts_today,0)+'</strong></div><div class="metric"><span>Posted sales today · all branches</span><strong>'+rs(data.posted_sales_today)+'</strong></div><div class="metric"><span>Low-stock SKUs · selected branch</span><strong>'+data.low_stock.length+'</strong></div></div>'+panelTable("Items to review","Active branch; below practice threshold",["SKU","Product","On hand","UOM"],data.low_stock.map(p=>[h(p.sku),h(p.name),units(p.qty),h(p.uom)]))+'<div class="callout">'+h(data.next_step)+'</div>'}
async function render(){
 $("crumb").textContent=labels[page];document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.page===page));
 if(page==="briefing"){$("content").innerHTML=briefing(await api("/api/brief?branch="+encodeURIComponent(branch)));return;}
 if(page==="reports"){await renderReports();return;}
 if(page==="catalog"){await renderCatalog();return;}
 if(page==="organization"){await renderOrganization();return;}
 if(page==="users"){$("content").innerHTML=users(await api("/api/users"));return;}
 $("content").innerHTML=({dashboard,pos,stock,products,receipts,audit,planner}[page]||pos)();
}
async function mutate(url,data,success){if(busy)return;busy=true;try{await api(url,data);await refresh();await render();toast(success);}catch(e){toast(e.message,true);}finally{busy=false}}
async function checkout(){
 if(busy||!cartList().length)return;
 key=key||uuid();busy=true;drawCart();
 try{const r=await api("/api/checkout",{branch,method,key,lines:cartList().map(({p,qty})=>({sku:p.sku,quantity:String(qty),expected_unit_price:p.unit_price}))});cart={};key="";await refresh();await render();showReceipt(r);toast("Practice receipt posted. Stock updated.");}
 catch(e){toast(e.message,true);}finally{busy=false;drawCart();}
}
document.addEventListener("click",async e=>{
 const b=e.target.closest("[data-page],[data-action],[data-product],[data-remove],[data-receipt],[data-edit]");if(!b||b.disabled||busy)return;
 try{
 if(b.dataset.page){page=b.dataset.page;await render();return}
 if(b.dataset.product){let p=product(b.dataset.product),next=Number(cart[p.sku]||0)+(p.uom==="KG"?.1:1);next=Math.round(next*1000)/1000;if(next>p.qty/1000){toast("Insufficient stock.",true);return;}cart[p.sku]=next;resetKey();drawCart();return}
 if(b.dataset.remove){delete cart[b.dataset.remove];resetKey();drawCart();return}
 if(b.dataset.receipt){showReceipt(await api("/api/receipts/"+b.dataset.receipt));return}
 if(b.dataset.edit){let p=product(b.dataset.edit);$("p-sku").value=p.sku;$("p-sku").readOnly=true;$("p-name").value=p.name;$("p-category").value=p.category;$("p-uom").value=p.uom;$("p-price").value=(p.unit_price/100).toFixed(2);$("p-active").value=String(Boolean(p.active));$("p-name").focus();return;}
 switch(b.dataset.action){
  case "logout":await api("/api/logout",{});await boot();break;
  case "clear":cart={};resetKey();drawCart();break;
  case "checkout":await checkout();break;
  case "close":$("dialog").close();break;
  case "print":window.print();break;
  case "new-product":$("product-form").reset();$("p-sku").readOnly=false;$("p-sku").focus();break;
  case "show-reverse":$("reverse-area").innerHTML='<form id="reverse-form" class="stack" style="margin-top:15px"><div class="callout">Training reversal only. No payment is refunded. Restock only if safe and resellable.</div><label>Reason<input id="reason" required maxlength="250"></label><label>Disposition<select id="disposition"><option value="discard">Do not return to sellable stock</option><option value="restock">Return all items to sellable stock</option></select></label><button class="danger">Confirm full reversal</button></form>';break;
 }
 }catch(err){toast(err.message,true);}
});
document.addEventListener("input",e=>{
 if(e.target.id==="search"){filter=e.target.value;$("tiles").innerHTML=productTiles();}
});
document.addEventListener("change",async e=>{
 if(busy)return;
 try{
 if(e.target.id==="branch-select"){
   if(cartList().length&&!confirm("Clear the current cart and switch branches?")){e.target.value=branch;return;}
   branch=e.target.value;cart={};resetKey();filter="";category="";await refresh();shell();await render();
 }else if(e.target.id==="category"){category=e.target.value;$("tiles").innerHTML=productTiles();}
 else if(e.target.id==="payment"){method=e.target.value;resetKey();}
 else if(e.target.dataset.qty){const sku=e.target.dataset.qty,q=Number(e.target.value),p=product(sku);if(!Number.isFinite(q)||q<=0||q>p.qty/1000||(p.uom==="PCS"&&!Number.isInteger(q))||Math.abs(q*1000-Math.round(q*1000))>1e-6){toast("Enter a valid available quantity.",true);drawCart();return;}cart[sku]=q;resetKey();drawCart();}
 }catch(err){toast(err.message,true);}
});
document.addEventListener("submit",async e=>{
 const id=e.target.id;if(!["auth","receive-form","transfer-form","product-form","user-form","reverse-form","plan-form"].includes(id))return;
 e.preventDefault();if(busy)return;
 if(id==="plan-form"){busy=true;try{const r=await api("/api/plan",{sku:$("plan-sku").value,forecast_a:$("forecast-a").value,forecast_b:$("forecast-b").value,safety_a:$("safety-a").value,safety_b:$("safety-b").value,capacity:$("plan-cap").value});$("plan-output").innerHTML=planResult(r);}catch(err){toast(err.message,true);}finally{busy=false;}return;}
 if(id==="auth"){
  busy=true;try{const s=await api("/api/session");await api(s.setup?"/api/setup":"/api/login",{username:$("username").value,password:$("password").value});await boot();}catch(err){toast(err.message,true);}finally{busy=false;}
 }else if(id==="receive-form")await mutate("/api/stock/receive",{branch,sku:$("receive-sku").value,quantity:$("receive-qty").value,reference:$("receive-ref").value},"Goods receipt posted.");
 else if(id==="transfer-form")await mutate("/api/stock/transfer",{source:branch,destination:$("transfer-dest").value,sku:$("transfer-sku").value,quantity:$("transfer-qty").value,reference:$("transfer-ref").value},"Stock moved between branches.");
 else if(id==="product-form")await mutate("/api/products",{sku:$("p-sku").value,name:$("p-name").value,category:$("p-category").value,uom:$("p-uom").value,unit_price:$("p-price").value,active:$("p-active").value==="true"},"Product master updated.");
 else if(id==="user-form")await mutate("/api/users",{username:$("new-username").value,password:$("new-password").value,role:$("new-role").value,branch:$("new-branch").value},"Account created.");
 else if(id==="reverse-form"&&selectedReceipt){
  busy=true;try{const r=await api("/api/receipts/"+selectedReceipt.id+"/reverse",{reason:$("reason").value,disposition:$("disposition").value});await refresh();await render();showReceipt(r);toast("Practice receipt reversed.");}catch(err){toast(err.message,true);}finally{busy=false;}
 }
});
boot();
