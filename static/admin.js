const entityLabels = {subscribers:"المشتركين",boxes:"علب التوزيع",dishes:"الصحون",plans:"الباقات",routers:"المتجر"};
const fields = {
  subscribers:[
    ["name","الاسم","text",true],["phone","رقم الهاتف","text",true],["box_id","علبة التوزيع","select-box",true],
    ["router_model","نوع الراوتر","text"],["plan_name","الباقة","text"],["price","السعر","number"],
    ["days_left","الأيام المتبقية","number"],["lat","خط العرض","number"],["lng","خط الطول","number"],["notes","ملاحظات","textarea"]
  ],
  boxes:[["name","اسم العلبة","text",true],["dish_id","الصحن الرئيسي","select-dish",true],["capacity","السعة","number"],
    ["lat","خط العرض","number"],["lng","خط الطول","number"],["status","الحالة","select-status"]],
  dishes:[["name","اسم الصحن","text",true],["location_area","المنطقة","text"],["lat","خط العرض","number"],
    ["lng","خط الطول","number"],["notes","ملاحظات","textarea"]],
  plans:[["name","اسم الباقة","text",true],["speed","السرعة","text"],["price","السعر الشهري","number"],
    ["description","الوصف","textarea"],["badge","شارة","text"],["is_active","متاحة للعرض","checkbox"]],
  routers:[["name","اسم المنتج","text",true],["specs","المواصفات","textarea"],["price","السعر","number"],
    ["tag","شارة","text"],["in_stock","متوفر","checkbox"]]
};
const titles={map:"الخريطة والبحث",subscribers:"إدارة المشتركين",boxes:"إدارة علب التوزيع",dishes:"إدارة الصحون الرئيسية",plans:"إدارة الباقات",routers:"إدارة المتجر والمعدات",backup:"الاستيراد والنسخ الاحتياطي",audit:"سجل النشاط"};
const cache={subscribers:[],boxes:[],dishes:[],plans:[],routers:[]};
let activeTab="map", editing=null, map, markerLayer, selectionMarker, currentMapData=[];
const $=selector=>document.querySelector(selector);
function toast(message,error=false){const node=$("#toast");node.textContent=message;node.className=`toast show${error?" error":""}`;setTimeout(()=>node.classList.remove("show"),3400)}
async function api(url,options={}){
  const response=await fetch(url,{...options,headers:{"Content-Type":"application/json",...(options.headers||{})}});
  if(response.status===401){location.href="/admin";throw new Error("انتهت الجلسة، يرجى تسجيل الدخول مجدداً")}
  if(!response.ok){let detail="حدث خطأ أثناء تنفيذ الطلب";try{detail=(await response.json()).detail||detail}catch{}throw new Error(detail)}
  return response.status===204?null:response.json();
}
function safe(value){return String(value??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function statusLabel(days){return days<=0?"منتهي":days<=3?"قارب على الانتهاء":"فعال"}
function renderTable(entity,rows){
  const host=$(`#table-${entity}`);if(!host)return;
  const keys=entity==="subscribers"?["name","phone","box_name","plan_name","price","days_left"]:entity==="boxes"?["name","dish_id","capacity","subscriber_count","status"]:entity==="dishes"?["name","location_area","subscriber_count","lat","lng"]:entity==="plans"?["name","speed","price","badge","is_active"]:["name","specs","price","in_stock"];
  const label={name:"الاسم",phone:"الهاتف",box_name:"العلبة",dish_id:"الصحن",plan_name:"الباقة",price:"السعر",days_left:"الأيام",capacity:"السعة",subscriber_count:"المشتركون",status:"الحالة",location_area:"المنطقة",lat:"خط العرض",lng:"خط الطول",speed:"السرعة",badge:"شارة",is_active:"فعالة",specs:"المواصفات",in_stock:"متوفر"};
  const visible=rows.slice(0,500);
  host.innerHTML=`<div class="data-table-wrap"><table class="data-table"><thead><tr>${keys.map(key=>`<th>${label[key]}</th>`).join("")}<th>إجراءات</th></tr></thead><tbody>${visible.map(row=>`<tr>${keys.map(key=>{
    let value=row[key];if(key==="dish_id")value=cache.dishes.find(d=>d.id===value)?.name||"";
    if(key==="days_left"){
      const tone=Number(value)<=0?"expired":Number(value)<=3?"soon":"";
      value=`<span class="badge ${tone}">${safe(statusLabel(Number(value)))}</span>`;
    }
    else if(["is_active","in_stock"].includes(key))value=value?"نعم":"لا";
    return `<td>${key==="days_left"?value:safe(value)}</td>`;
  }).join("")}<td><div class="table-actions">${entity==="subscribers"?`<button class="small-button" data-renew="${row.id}">تجديد 30 يوم</button>`:""}<button class="small-button" data-edit="${entity}:${row.id}">تعديل</button><button class="small-button danger" data-delete="${entity}:${row.id}">حذف</button></div></td></tr>`).join("")||`<tr><td colspan="${keys.length+1}">لا توجد سجلات.</td></tr>`}</tbody></table></div>`;
}
async function loadEntity(entity){
  cache[entity]=await api(`/api/admin/records/${entity}`);
  renderTable(entity,cache[entity]);
}
async function loadEverything(){
  for(const entity of Object.keys(entityLabels))await loadEntity(entity);
  fillFilters();
  [["#kpi-subscribers",cache.subscribers.length],["#kpi-boxes",cache.boxes.length],
    ["#kpi-dishes",cache.dishes.length],["#kpi-plans",cache.plans.filter(plan=>plan.is_active).length]]
    .forEach(([selector,value])=>{
      const node=$(selector);if(!node)return;
      const target=Number(value),duration=window.matchMedia("(prefers-reduced-motion: reduce)").matches?0:700,start=performance.now();
      const tick=now=>{
        const progress=duration?Math.min((now-start)/duration,1):1;
        node.textContent=Math.round(target*(1-Math.pow(1-progress,4))).toLocaleString("ar");
        if(progress<1)requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
}
function fillFilters(){
  $("#filter-dish").innerHTML='<option value="">كل الصحون</option>'+cache.dishes.map(x=>`<option value="${x.id}">${safe(x.name)}</option>`).join("");
  $("#filter-box").innerHTML='<option value="">كل العلب</option>'+cache.boxes.map(x=>`<option value="${x.id}">${safe(x.name)}</option>`).join("");
}
function openForm(entity,row=null){
  editing={entity,id:row?.id??null};
  $("#dialog-kicker").textContent=entityLabels[entity];
  $("#dialog-title").textContent=row?"تعديل سجل":"إضافة سجل";
  $("#form-fields").innerHTML=fields[entity].map(([key,label,type,required])=>{
    const value=row?.[key]??(key==="capacity"?16:key==="days_left"?30:key==="is_active"||key==="in_stock"?true:"");
    let input="";
    if(type==="select-box")input=`<select name="${key}" required>${cache.boxes.map(item=>`<option value="${item.id}" ${String(value)===String(item.id)?"selected":""}>${safe(item.name)}</option>`).join("")}</select>`;
    else if(type==="select-dish")input=`<select name="${key}" required>${cache.dishes.map(item=>`<option value="${item.id}" ${String(value)===String(item.id)?"selected":""}>${safe(item.name)}</option>`).join("")}</select>`;
    else if(type==="select-status")input=`<select name="${key}"><option value="active" ${value==="active"?"selected":""}>فعالة</option><option value="maintenance" ${value==="maintenance"?"selected":""}>صيانة</option></select>`;
    else if(type==="textarea")input=`<textarea name="${key}">${safe(value)}</textarea>`;
    else if(type==="checkbox")input=`<input type="checkbox" name="${key}" ${value?"checked":""}>`;
    else input=`<input name="${key}" type="${type}" value="${safe(value)}" ${required?"required":""} ${type==="number"&&["lat","lng"].includes(key)?'step="any"':type==="number"?'min="0"':''}>`;
    return `<label class="form-field ${type==="textarea"?"wide":""}">${label}${input}</label>`;
  }).join("");
  $("#record-dialog").showModal();
}
async function saveForm(event){
  event.preventDefault();
  const body={};for(const [key,,type] of fields[editing.entity]){
    const input=$(`[name="${key}"]`);
    if(type==="checkbox")body[key]=input.checked;
    else if(type==="number")body[key]=input.value===""?null:Number(input.value);
    else body[key]=input.value.trim();
  }
  try{
    const url=`/api/admin/records/${editing.entity}${editing.id?"/"+editing.id:""}`;
    await api(url,{method:editing.id?"PUT":"POST",body:JSON.stringify(body)});
    $("#record-dialog").close();toast("تم حفظ البيانات بنجاح");await loadEverything();if(activeTab==="map")await refreshMap();
  }catch(error){toast(error.message,true)}
}
async function removeRecord(entity,id){
  if(!confirm("هل أنت متأكد من حذف هذا السجل؟"))return;
  try{await api(`/api/admin/records/${entity}/${id}`,{method:"DELETE"});toast("تم الحذف");await loadEverything();if(activeTab==="map")await refreshMap()}catch(error){toast(error.message,true)}
}
function activateTab(tab){
  activeTab=tab;document.querySelectorAll(".nav-item").forEach(button=>button.classList.toggle("active",button.dataset.tab===tab));
  document.querySelectorAll(".admin-panel").forEach(panel=>panel.classList.toggle("active",panel.id===`panel-${tab}`));
  $("#page-title").textContent=titles[tab];
  if(tab==="map"){setTimeout(()=>{if(!map)initMap();else map.invalidateSize();refreshMap()},80)}
  if(entityLabels[tab])loadEntity(tab).catch(error=>toast(error.message,true));
  if(tab==="audit")loadAudit();
}
function initMap(){
  if(!window.L){toast("تعذر تحميل مكتبة الخريطة",true);return}
  map=L.map("admin-map").setView([36.1900,37.1300],13);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:"© OpenStreetMap"}).addTo(map);
  markerLayer=L.layerGroup().addTo(map);
  map.on("click",event=>{
    const lat=event.latlng.lat.toFixed(6),lng=event.latlng.lng.toFixed(6);
    const latInput=$('#form-fields [name="lat"]'),lngInput=$('#form-fields [name="lng"]');
    if(latInput&&lngInput){latInput.value=lat;lngInput.value=lng;if(selectionMarker)map.removeLayer(selectionMarker);selectionMarker=L.marker(event.latlng).addTo(map)}
  });
}
function pinColor(days){return days<=0?"#dc645f":days<=3?"#e6a544":"#4b9e63"}
function refreshMap(){
  if(!map)return Promise.resolve();
  return api("/api/admin/map-data").then(data=>{
    currentMapData=data.subscribers;markerLayer.clearLayers();
    const icon=(color,tower=false)=>L.divIcon({className:"custom-pin",html:tower
      ?`<span style="display:grid;place-items:center;width:25px;height:25px;border:2px solid #fff;background:${color};border-radius:7px;box-shadow:0 1px 5px #0008"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round"><path d="M12 3 6 21m6-18 6 18M8 14h8M7 18h10M10 9h4M9 5a4 4 0 0 1 6 0"/></svg></span>`
      :`<span style="display:block;width:13px;height:13px;border:2px solid #fff;background:${color};border-radius:50%;box-shadow:0 1px 5px #0008"></span>`,
      iconSize:tower?[25,25]:[13,13],iconAnchor:tower?[12,12]:[6,6]});
    data.dishes.forEach(d=>{if(d.lat!=null&&d.lng!=null)L.marker([d.lat,d.lng],{icon:icon("#536e46",true)}).bindPopup(`<strong>${safe(d.name)}</strong><br>${safe(d.location_area||"")}`).addTo(markerLayer)});
    data.boxes.forEach(b=>{if(b.lat!=null&&b.lng!=null)L.marker([b.lat,b.lng],{icon:icon("#547caa",true)}).bindPopup(`<strong>${safe(b.name)}</strong><br>المشتركون: ${b.subscriber_count} / ${b.capacity}`).addTo(markerLayer)});
    data.subscribers.forEach(s=>{if(s.lat==null||s.lng==null)return;L.marker([s.lat,s.lng],{icon:icon(pinColor(s.days_left))})
      .bindPopup(`<div class="map-popup"><strong>${safe(s.name)}</strong><br>الهاتف: ${safe(s.phone)}<br>العلبة: ${safe(s.box_name)}<br>الصحن: ${safe(s.dish_name)}<br>الراوتر: ${safe(s.router_model)}<br>الباقة: ${safe(s.plan_name)}<br>الأيام المتبقية: ${s.days_left}</div>`)
      .on("click",()=>{$("#map-search").value=s.name;renderMapResults()}).addTo(markerLayer)});
    renderMapResults();
  }).catch(error=>toast(error.message,true));
}
function renderMapResults(){
  const query=$("#map-search").value.trim().toLowerCase(),dish=$("#filter-dish").value,box=$("#filter-box").value,status=$("#filter-status").value;
  const results=currentMapData.filter(s=>(!query||s.name.toLowerCase().includes(query)||s.phone.toLowerCase().includes(query))&&(!dish||String(s.dish_id)===dish)&&(!box||String(s.box_id)===box)&&(!status||(status==="active"&&s.days_left>3)||(status==="soon"&&s.days_left>0&&s.days_left<=3)||(status==="expired"&&s.days_left<=0)));
  $("#map-results").innerHTML=`<div class="data-table-wrap"><table class="data-table"><thead><tr><th>المشترك</th><th>الهاتف</th><th>العلبة</th><th>الصحن</th><th>الأيام</th><th>الحالة</th></tr></thead><tbody>${results.slice(0,100).map(s=>`<tr data-lat="${s.lat??""}" data-lng="${s.lng??""}"><td>${safe(s.name)}</td><td>${safe(s.phone)}</td><td>${safe(s.box_name)}</td><td>${safe(s.dish_name)}</td><td>${s.days_left}</td><td>${safe(statusLabel(s.days_left))}</td></tr>`).join("")||'<tr><td colspan="6">لا توجد نتائج مطابقة.</td></tr>'}</tbody></table></div>`;
  $("#map-results").querySelectorAll("tbody tr[data-lat]").forEach(row=>row.addEventListener("click",()=>{const lat=Number(row.dataset.lat),lng=Number(row.dataset.lng);if(Number.isFinite(lat)&&Number.isFinite(lng)&&map)map.setView([lat,lng],17)}));
}
async function loadAudit(){
  try{const rows=await api("/api/admin/audit");$("#table-audit").innerHTML=`<div class="data-table-wrap"><table class="data-table"><thead><tr><th>الوقت</th><th>الإجراء</th><th>التفاصيل</th></tr></thead><tbody>${rows.map(row=>`<tr><td>${safe(row.created_at)}</td><td>${safe(row.action)}</td><td>${safe(row.details)}</td></tr>`).join("")||'<tr><td colspan="3">لا توجد أنشطة مسجلة.</td></tr>'}</tbody></table></div>`}catch(error){toast(error.message,true)}
}
document.querySelectorAll(".nav-item").forEach(button=>button.addEventListener("click",()=>activateTab(button.dataset.tab)));
document.addEventListener("click",event=>{
  const create=event.target.closest("[data-create]");if(create){openForm(create.dataset.create);return}
  const edit=event.target.closest("[data-edit]");if(edit){const [entity,id]=edit.dataset.edit.split(":");openForm(entity,cache[entity].find(row=>row.id===Number(id)));return}
  const remove=event.target.closest("[data-delete]");if(remove){const [entity,id]=remove.dataset.delete.split(":");removeRecord(entity,id);return}
  const renew=event.target.closest("[data-renew]");if(renew){api(`/api/admin/subscribers/${renew.dataset.renew}/renew`,{method:"POST"}).then(()=>{toast("تم تجديد الاشتراك 30 يوماً");loadEverything()}).catch(error=>toast(error.message,true))}
});
$("#record-form").addEventListener("submit",saveForm);
$("#dialog-close").addEventListener("click",()=>$("#record-dialog").close());
$("#cancel-dialog").addEventListener("click",()=>$("#record-dialog").close());
$("#map-search").addEventListener("input",renderMapResults);
["filter-dish","filter-box","filter-status"].forEach(id=>$("#"+id).addEventListener("change",renderMapResults));
$("#refresh-audit").addEventListener("click",loadAudit);
$("#import-form").addEventListener("submit",async event=>{
  event.preventDefault();const button=event.currentTarget.querySelector("button");button.disabled=true;
  try{const form=new FormData(event.currentTarget);const response=await fetch("/api/admin/import-excel",{method:"POST",body:form});const report=await response.json();if(!response.ok)throw new Error(report.detail||"فشل الاستيراد");
    $("#import-report").innerHTML=`<div class="notice">${report.imported} صف مستورد، ${report.skipped} صف متجاوز.${report.errors.length?`<details><summary>تفاصيل الصفوف المتجاوزة</summary><ul>${report.errors.map(e=>`<li>صف ${e.row}: ${safe(e.reason)}</li>`).join("")}</ul></details>`:""}</div>`;
    toast("اكتمل الاستيراد");await loadEverything();
  }catch(error){toast(error.message,true)}finally{button.disabled=false}
});
loadEverything().then(()=>activateTab("map")).catch(error=>toast(error.message,true));
