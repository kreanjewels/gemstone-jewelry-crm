"use strict";
const $ = s => document.querySelector(s);
let state, section = "Overview", timer;
const labels = {Followups:"Follow-ups"};
const labelsFor = s => labels[s] || s;
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function button(text, fn, cls) {
  const b = el("button",text,cls);
  b.type = "button";
  b.onclick = fn;
  return b;
}
function notice(text) {
  $("#notice").textContent = text;
  clearTimeout(timer);
  timer = setTimeout(() => $("#notice").textContent = "", 5500);
}
async function api(action, data) {
  const response = await fetch("/api/"+action, data === undefined ? {} : {
    method:"POST",headers:{"Content-Type":"application/json","X-Facet-Request":"1"},body:JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 401 && action !== "login") signedOut();
    throw Error(result.error || "Request failed.");
  }
  return result;
}
function signedOut() {
  state = null;
  section = "Overview";
  $("dialog").close();
  $("#workspace").hidden = $("#logout").hidden = true;
  $("#signin").hidden = false;
  $("#content").replaceChildren();
}
async function reload() {
  state = await api("state");
  $("#signin").hidden = true;
  $("#workspace").hidden = $("#logout").hidden = false;
  render();
}
$("#login").onsubmit = async e => {
  e.preventDefault();
  try {
    await api("login",Object.fromEntries(new FormData(e.target)));
    e.target.reset();
    await reload();
  } catch (err) { notice(err.message); }
};
$("#logout").onclick = async () => {
  try { await api("logout",{}); signedOut(); } catch (err) { notice(err.message); }
};
const go = async name => {
  section = name;
  try { await reload(); } catch (err) { notice(err.message); }
};
function linked(field, value) {
  const table = {Contact:"Contacts",Item:"Inventory"}[field];
  return table ? state.records[table].find(r => r.id === value)?.Name || "—" : value ?? "";
}
function grid(headers, rows) {
  const wrap = el("div",null,"scroll"), table = el("table"), tr = el("tr");
  headers.forEach(h => tr.append(el("th",h)));
  table.createTHead().append(tr);
  const body = table.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    for (const value of values) row.insertCell().append(value instanceof Node ? value : document.createTextNode(value));
  }
  wrap.append(table);
  return wrap;
}
function render() {
  const nav = $("nav"), head = $("#heading"), content = $("#content");
  nav.replaceChildren();
  for (const name of ["Overview",...Object.keys(state.fields)]) {
    nav.append(button(labelsFor(name),() => go(name),name===section?"active":""));
  }
  head.replaceChildren(el("h1",labelsFor(section)));
  content.replaceChildren();
  if (section === "Overview") {
    const cards = el("div",null,"cards");
    for (const [name,records] of Object.entries(state.records)) {
      const card = button(labelsFor(name),() => go(name),"card");
      card.append(el("b",records.length));
      cards.append(card);
    }
    content.append(cards,el("h2","Upcoming follow-ups"));
    const open = state.records.Followups.filter(r => r.Status==="Open").sort((a,b)=>a.Due.localeCompare(b.Due));
    content.append(open.length ? grid(["Due","Task","Contact"],open.slice(0,10).map(r=>[r.Due,button(r.Name,()=>editor("Followups",r),"link"),linked("Contact",r.Contact)])) : el("p","No open follow-ups."));
    if (state.user.admin) content.append(button("Add team member",()=>editor("staff"),"secondary"));
    return;
  }
  const tools = el("div",null,"tools"), search = el("input"), list = el("div");
  search.placeholder = "Search "+labelsFor(section).toLowerCase();
  search.setAttribute("aria-label",search.placeholder);
  tools.append(search,button("Add record",()=>editor(section)),button("Refresh",()=>go(section),"secondary"));
  content.append(tools,list);
  function draw() {
    const fields = state.fields[section], headers = [...fields];
    if (section==="Inventory") headers.splice(2,0,"Availability");
    const rows = [];
    for (const record of state.records[section]) {
      const values = fields.map(f=>linked(f,record[f]));
      if (section==="Inventory") {
        const deal = state.records.Deals.find(d=>d.Item===record.id && ["Reserved","Won"].includes(d.Stage));
        values.splice(2,0,deal?.Stage==="Won"?"Sold":deal?.Stage || "Available");
      }
      if (!values.join(" ").toLowerCase().includes(search.value.toLowerCase())) continue;
      values[0] = button(record.Name,()=>editor(section,record),"link");
      rows.push(values);
    }
    list.replaceChildren(rows.length ? grid(headers,rows) : el("p",search.value?"No matching records.":"No records yet."));
  }
  search.oninput = draw;
  draw();
}
function editor(table, record) {
  const staff = table==="staff", dialog = $("dialog"), form = $("#editor"), inputs = $("#inputs");
  form.querySelector("h2").textContent = staff?"Add team member":(record?"Edit":"Add")+" record · "+labelsFor(table);
  form.querySelector("[role=alert]").textContent = "";
  inputs.replaceChildren();
  const fields = staff ? ["username","password"] : state.fields[table];
  for (const f of fields) {
    const label = el("label",f==="password"?"Password (12+ characters)":f);
    const related = {Contact:"Contacts",Item:"Inventory"}[f];
    let control;
    if (related || state.options[f]) {
      control = el("select");
      if (related) {
        control.add(new Option("Choose "+f.toLowerCase(),""));
        state.records[related].forEach(r=>control.add(new Option(r.Name+" · "+(r.SKU || "#"+r.id),r.id)));
      } else state.options[f].forEach(v=>control.add(new Option(v,v)));
    } else {
      control = el(f==="Notes"?"textarea":"input");
      if (f==="password") { control.type="password"; control.minLength=12; control.autocomplete="new-password"; }
      if (f==="Due") control.type="date";
      if (f==="Email") control.type="email";
      if (["Carats","Amount"].includes(f)) { control.type="number"; control.min="0"; control.step=f==="Carats"?".0001":".01"; }
    }
    control.name=f;
    control.required=staff || state.required.includes(f);
    if (record) control.value=record[f]??"";
    label.append(control);
    inputs.append(label);
  }
  form.querySelector(".remove")?.remove();
  if (record) {
    form.querySelector("footer").prepend(button("Delete",async ()=>{
      if (!confirm("Delete this record?")) return;
      try {
        await api("delete",{table,id:record.id,original:record});
        dialog.close(); await reload();
      } catch(err) { form.querySelector("[role=alert]").textContent=err.message; }
    },"remove secondary"));
  }
  form.onsubmit=async e=>{
    e.preventDefault();
    const values=Object.fromEntries(new FormData(form));
    try {
      await api(staff?"staff":"save",staff?values:{table,id:record?.id,original:record,values});
      dialog.close(); await reload(); notice(staff?"Team member added.":"Record saved.");
    } catch(err) { form.querySelector("[role=alert]").textContent=err.message; }
  };
  dialog.showModal();
}
$("#cancel").onclick=()=>$("dialog").close();
reload().catch(err=>{if(err.message!=="Sign in to continue.") notice(err.message);});
