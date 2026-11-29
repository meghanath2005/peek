"use strict";
const byId = id => document.getElementById(id);
const percent = n => (100*n).toFixed(1) + "%";
const icons = {
 grid:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
 layers:"m12 3 9 5-9 5-9-5z M3 12l9 5 9-5 M3 16l9 5 9-5",
 chat:"M4 4h16v12H9l-5 4z M8 9h8", users:"M16 21H3v-3c0-5 13-5 13 0z M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M18 8a3 3 0 0 1 0 6 M18 16q4 0 4 5",
 print:"M7 8V3h10v5 M7 17H3V8h18v9h-4 M7 14h10v7H7z",case:"M3 7h18v13H3z M8 7V4h8v3 M9 13h6 M12 10v6"};
document.querySelectorAll("[data-icon]").forEach(el=>{
 const ns="http://www.w3.org/2000/svg", svg=document.createElementNS(ns,"svg"), p=document.createElementNS(ns,"path");
 svg.setAttribute("viewBox","0 0 24 24"); svg.setAttribute("aria-hidden","true");
 Object.entries({d:icons[el.dataset.icon],fill:"none",stroke:"currentColor","stroke-width":"1.6","stroke-linejoin":"round","stroke-linecap":"round"}).forEach(([k,v])=>p.setAttribute(k,v));
 svg.append(p);el.append(svg);
});
function drawWaves(){
 const canvas=byId("waves"), w=canvas.clientWidth,h=canvas.clientHeight;
 if(!w||!h)return;
 const d=window.devicePixelRatio||1;canvas.width=w*d;canvas.height=h*d;
 const ctx=canvas.getContext("2d");ctx.scale(d,d);ctx.lineWidth=.8;
 for(let i=0;i<65;i++){
  ctx.beginPath();ctx.strokeStyle="rgba(195,173,234,"+(0.10+i*.0016)+")";
  for(let x=0;x<=w+3;x+=3){
   const y=h*(.55+.19*Math.sin(x/w*6+i*.035))+(i-32)*2.55+24*Math.cos(x/w*9+i*.07);
   if(x===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
  }ctx.stroke();
 }
}
new ResizeObserver(drawWaves).observe(byId("waves"));
let cards=[], active, fresh, saved;
function node(tag,text,cls){const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e}
function render(card){
 active=card;
 byId("report").classList.remove("waiting"); byId("print").disabled=false; byId("simulate").disabled=false;
 byId("percent").textContent=percent(card.probability);
 byId("ring").style.setProperty("--portion",percent(card.probability));
 const positive=card.probability>=.5;
 byId("decision").textContent=positive?"Positive prediction":"Negative prediction";byId("decision").classList.toggle("pos",positive);
 byId("baseline").textContent="Training reference "+percent(card.reference)+". All inputs together shift it to "+percent(card.probability)+".";
 const peak=Math.max(.01,...card.factors.map(f=>Math.abs(f.pp)));
 byId("bars").replaceChildren(...card.factors.map(f=>{
  const row=node("div","","factor"), line=node("div","","factorline"),track=node("div","","track"),bar=node("i","");
  line.append(node("span",f.name+" · "+f.value),node("b",(f.pp>0?"+":"")+f.pp.toFixed(1)+" pp"));
  bar.style.width=(Math.abs(f.pp)/peak*100)+"%";bar.classList.toggle("up",f.pp>0);
  track.append(bar);row.append(line,track);return row;
 }));
 byId("scenarioText").textContent=card.scenario?
 "Saved DiCE scenario: BMI "+card.scenario["BMI before"]+" → "+card.scenario["BMI after"]+", waist "+card.scenario["Waist cm before"]+" → "+card.scenario["Waist cm after"]+" cm. Simulated probability "+percent(card.scenario["Simulated probability"])+"."
 :"Change BMI or waist circumference to see how the model score responds.";
 byId("bench").replaceChildren();
 const host=node("div","");byId("bench").append(host);window.MetaEditor.renderBenchmarks(card,host);
}
function library(){
 const filter=byId("filter").value;
 byId("records").replaceChildren(...cards.filter(c=>filter==="All decisions"||(c.probability>=.5)===(filter==="Positive")).map(c=>{
 const button=node("button","");button.append(node("b","Case "+c.id),node("p",(c.probability>=.5?"Positive":"Negative")+" · "+percent(c.probability)));
 button.onclick=()=>{saved=c;location.hash="case"};return button;
 }));
}
function switchView(){
 const name=["library","case"].includes(location.hash.slice(1))?location.hash.slice(1):"overview";
 document.querySelectorAll(".view").forEach(v=>v.hidden=v.id!==name);
 document.querySelectorAll("[data-view]").forEach(b=>{const selected=b.dataset.view===name;b.classList.toggle("active",selected);if(selected)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
 if(name==="case" && !saved){location.replace("#library");return}
 if(name==="overview"){byId("live-output").append(byId("report"));fresh?render(fresh):empty()}
 if(name==="case"){byId("saved-output").append(byId("report"));byId("case-title").textContent="Research case "+saved.id;render(saved)}
 const title=byId(name).querySelector("h1").textContent;byId("crumb").textContent=title;document.title=title+" · MetaLens";if(name==="library")library();window.scrollTo(0,0);
}
document.querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>location.hash=b.dataset.view);
window.addEventListener("hashchange",switchView);switchView();
byId("filter").onchange=library;
byId("print").onclick=()=>window.print();

byId("simulate").onclick=()=>active&&window.MetaEditor.openScenario(active);
async function load(){
 try{
  const response=await fetch("/api/cards");if(!response.ok)throw Error((await response.json()).detail);
  const data=await response.json();cards=data.cards;
  library();
 }catch(error){byId("notice").textContent="Case data unavailable. "+error.message}
}
load();

function empty(){
 byId("baseline").textContent="";
 active=null; byId("report").classList.add("waiting");byId("percent").textContent="—";
 byId("ring").style.setProperty("--portion","0%");byId("decision").textContent="Awaiting inputs";byId("decision").classList.remove("pos");
 byId("bars").replaceChildren(node("p","Signed contributions appear after scoring.","placeholder"));
 byId("bench").replaceChildren(node("p","FLI and HSI will be calculated from the submitted measurements.","placeholder"));
 byId("scenarioText").textContent="Score the assessment to explore changes in BMI and waist circumference.";
 byId("print").disabled=true;byId("simulate").disabled=true;
}
window.MetaEditor.newAssessment(byId("intake"),card=>{
 fresh=card;
 if(!byId("overview").hidden){
  render(card);byId("live-output").scrollIntoView({block:"start",behavior:"smooth"});
 }
},()=>{fresh=null;if(!byId("overview").hidden)empty()});
