Chart.register(ChartDataLabels);

let state = null;
const charts = {};
const colors = ["#A98E55","#6EA8FE","#54D39A","#B18CFF","#FFB86B","#64D2FF","#EF6B73","#D1B36F","#7C8BA6","#2DD4BF"];

const euro = v => new Intl.NumberFormat("fr-FR",{style:"currency",currency:"EUR",maximumFractionDigits:0}).format(Number(v||0));
const pct = v => `${Number(v||0).toFixed(1).replace(".",",")} %`;
const num = v => new Intl.NumberFormat("fr-FR",{maximumFractionDigits:2}).format(Number(v||0));

document.addEventListener("DOMContentLoaded", async () => {
  setupNav();
  setupButtons();
  await load();
});

function setupNav(){
  document.querySelectorAll(".nav-item").forEach(btn=>{
    btn.addEventListener("click",()=>{
      document.querySelectorAll(".nav-item").forEach(x=>x.classList.remove("active"));
      document.querySelectorAll(".view").forEach(x=>x.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(btn.dataset.view).classList.add("active");
      setTimeout(renderCharts, 80);
    });
  });
}

function setupButtons(){
  document.getElementById("refreshPricesBtn").onclick = refreshPrices;
  document.getElementById("refreshPricesBtn2").onclick = refreshPrices;
  document.getElementById("importBtn").onclick = importFile;
  document.getElementById("snapshotBtn").onclick = createSnapshot;
  document.getElementById("showAddFormBtn").onclick = () => document.getElementById("addForm").classList.toggle("hidden");
  document.getElementById("positionSearch").oninput = renderPositions;
  ["shockGold","shockClo","shockHy","shockInfra","shockDef"].forEach(id=>document.getElementById(id).oninput = renderScenario);
}

async function load(){
  const res = await fetch("/api/bootstrap");
  state = await res.json();
  renderAll();
  document.getElementById("last-refresh").textContent = new Date().toLocaleString("fr-FR");
}

function renderAll(){
  renderKPIs();
  renderAlerts();
  renderPositions();
  renderAddForm();
  renderExecution();
  renderCashflow();
  renderRiskHeatmap();
  renderSnapshots();
  renderDecisions();
  renderSettings();
  renderScenario();
  renderCharts();
}

function kpi(label,value,sub){
  return `<div class="kpi"><div class="kpi-label">${label}</div><div class="kpi-value">${value}</div><div class="kpi-sub">${sub||""}</div></div>`;
}

function renderKPIs(){
  const k = state.kpis;
  document.getElementById("kpiGrid").innerHTML = [
    kpi("Total piloté", euro(k.total_current), `Cible ${euro(k.total_target)}`),
    kpi("Poche investie", euro(k.invested), "moteur patrimonial"),
    kpi("Réserve sécurité", euro(k.security + k.reserve), "locale + externalisée"),
    kpi("Rendement central", pct(k.central_yield), `${euro(k.central_income)} / an`),
    kpi("Cash-flow lissé", euro(k.cashflow_monthly), `${euro(k.cashflow_annual)} / an`),
    kpi("Risque global", `${num(k.risk_score)}/10`, `Top 3 : ${pct(k.top3_weight)}`),
  ].join("");
}

function renderAlerts(){
  const alerts = [];
  if(state.kpis.missing_yahoo_symbols > 0) alerts.push(["warn", `${state.kpis.missing_yahoo_symbols} lignes sans Yahoo Symbol : le refresh prix ne pourra pas fonctionner dessus.`]);
  if(state.kpis.gold_exposure > 15) alerts.push(["warn", `Exposition or élevée : ${pct(state.kpis.gold_exposure)}.`]);
  if(state.kpis.top3_weight > 55) alerts.push(["danger", `Concentration top 3 élevée : ${pct(state.kpis.top3_weight)}.`]);
  if(!alerts.length) alerts.push(["", "Aucune alerte critique. Le cockpit est cohérent avec la stratégie."]);
  document.getElementById("alerts").innerHTML = alerts.map(a=>`<div class="alert ${a[0]}">${a[1]}</div>`).join("");
}

function chartOptions(extra={}){
  return {
    responsive:true,
    maintainAspectRatio:false,
    plugins:{
      legend:{display:false},
      tooltip:{callbacks:{label:(c)=>`${c.label}: ${euro(c.raw)}`}},
      datalabels:{
        color:"#E9EDF7",
        formatter:(v,ctx)=>{
          const total = ctx.chart.data.datasets[0].data.reduce((a,b)=>a+Number(b||0),0);
          const p = total ? v/total*100 : 0;
          return p >= 6 ? `${ctx.chart.data.labels[ctx.dataIndex]}\n${p.toFixed(0)}%` : "";
        },
        font:{weight:"700",size:11},
        textAlign:"center",
        clamp:true
      }
    },
    ...extra
  };
}

function destroy(id){ if(charts[id]){ charts[id].destroy(); delete charts[id]; } }

function doughnut(id, labels, values){
  destroy(id);
  charts[id] = new Chart(document.getElementById(id), {
    type:"doughnut",
    data:{labels, datasets:[{data:values, backgroundColor:colors, borderColor:"#070A12", borderWidth:3}]},
    options: chartOptions({cutout:"62%"})
  });
}

function bar(id, labels, values, horizontal=false){
  destroy(id);
  charts[id] = new Chart(document.getElementById(id), {
    type:"bar",
    data:{labels, datasets:[{data:values, backgroundColor:colors[1], borderRadius:8}]},
    options:{
      responsive:true, maintainAspectRatio:false, indexAxis: horizontal ? "y":"x",
      plugins:{legend:{display:false}, datalabels:{display:false}, tooltip:{callbacks:{label:c=>euro(c.raw)}}},
      scales:{x:{ticks:{color:"#8B96AC"},grid:{color:"rgba(255,255,255,.05)"}},y:{ticks:{color:"#8B96AC"},grid:{color:"rgba(255,255,255,.05)"}}}
    }
  });
}

function line(id, labels, values, label="Valeur"){
  destroy(id);
  charts[id] = new Chart(document.getElementById(id), {
    type:"line",
    data:{labels, datasets:[{label, data:values, borderColor:"#A98E55", backgroundColor:"rgba(169,142,85,.15)", fill:true, tension:.35}]},
    options:{responsive:true, maintainAspectRatio:false, plugins:{legend:{display:false}, datalabels:{display:false}, tooltip:{callbacks:{label:c=>euro(c.raw)}}}, scales:{x:{ticks:{color:"#8B96AC"}}, y:{ticks:{color:"#8B96AC"}, grid:{color:"rgba(255,255,255,.05)"}}}}
  });
}

function renderCharts(){
  if(!state) return;
  doughnut("chartPocket", state.groups.by_pocket.map(x=>x.label), state.groups.by_pocket.map(x=>x.value));
  doughnut("chartAsset", state.groups.by_asset_class.map(x=>x.label), state.groups.by_asset_class.map(x=>x.value));
  line("chartValue", state.snapshots.map(x=>x.month), state.snapshots.map(x=>x.total_value));
  line("chartDrawdown", state.drawdown.map(x=>x.month), state.drawdown.map(x=>x.drawdown), "Drawdown");
  bar("chartPL", state.positions.slice().sort((a,b)=>Math.abs(b.pl)-Math.abs(a.pl)).slice(0,10).map(x=>x.ticker||x.product.slice(0,14)), state.positions.slice().sort((a,b)=>Math.abs(b.pl)-Math.abs(a.pl)).slice(0,10).map(x=>x.pl), true);
  bar("chartTopPositions", state.positions.slice().sort((a,b)=>b.current_value-a.current_value).slice(0,10).map(x=>x.ticker||x.product.slice(0,18)), state.positions.slice().sort((a,b)=>b.current_value-a.current_value).slice(0,10).map(x=>x.current_value), true);
  bar("chartProvider", state.groups.by_provider.map(x=>x.label), state.groups.by_provider.map(x=>x.value), true);
  bar("chartCurrency", state.groups.by_currency.map(x=>x.label), state.groups.by_currency.map(x=>x.value), true);
  bar("chartCashflow", state.positions.filter(x=>x.expected_cashflow>0).map(x=>x.ticker), state.positions.filter(x=>x.expected_cashflow>0).map(x=>x.expected_cashflow), false);
  renderTargetVsActual();
  renderWaterfall();
}

function renderTargetVsActual(){
  destroy("chartTargetVsActual");
  const labels = Array.from(new Set([...state.groups.target_by_pocket.map(x=>x.label), ...state.groups.by_pocket.map(x=>x.label)]));
  const target = labels.map(l => (state.groups.target_by_pocket.find(x=>x.label===l)||{}).value || 0);
  const actual = labels.map(l => (state.groups.by_pocket.find(x=>x.label===l)||{}).value || 0);
  charts.chartTargetVsActual = new Chart(document.getElementById("chartTargetVsActual"), {
    type:"bar",
    data:{labels, datasets:[{label:"Cible",data:target,backgroundColor:"#A98E55",borderRadius:8},{label:"Réel",data:actual,backgroundColor:"#6EA8FE",borderRadius:8}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{color:"#E9EDF7"}},datalabels:{display:false},tooltip:{callbacks:{label:c=>`${c.dataset.label}: ${euro(c.raw)}`}}}, scales:{x:{ticks:{color:"#8B96AC"}},y:{ticks:{color:"#8B96AC"},grid:{color:"rgba(255,255,255,.05)"}}}}
  });
}

function renderWaterfall(){
  destroy("chartWaterfall");
  const snaps = state.snapshots;
  const labels = snaps.map(x=>x.month);
  const vals = snaps.map((x,i)=> i===0 ? 0 : x.total_value - snaps[i-1].total_value);
  charts.chartWaterfall = new Chart(document.getElementById("chartWaterfall"), {
    type:"bar",
    data:{labels, datasets:[{data:vals, backgroundColor: vals.map(v=>v>=0?"#54D39A":"#EF6B73"), borderRadius:8}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},datalabels:{display:false},tooltip:{callbacks:{label:c=>euro(c.raw)}}}, scales:{x:{ticks:{color:"#8B96AC"}},y:{ticks:{color:"#8B96AC"},grid:{color:"rgba(255,255,255,.05)"}}}}
  });
}

function renderPositions(){
  const q = (document.getElementById("positionSearch")?.value || "").toLowerCase();
  const rows = state.positions.filter(p => JSON.stringify(p).toLowerCase().includes(q));
  document.getElementById("positionsTable").innerHTML = `
    <thead><tr>
      <th>ID</th><th>Produit</th><th>Yahoo Symbol</th><th>Plateforme</th><th>Poche</th><th>Qté</th><th>PRU</th><th>Prix</th><th>Valeur</th><th>P/L</th><th>Poids</th><th>Risque</th><th>Auto</th><th>Action</th>
    </tr></thead>
    <tbody>${rows.map(p=>`
      <tr>
        <td>${p.id}</td>
        <td><div>${p.product}</div><div class="muted">${p.isin || ""}</div></td>
        <td><input class="input" value="${p.yahoo_symbol||""}" onchange="quickUpdate(${p.id}, 'yahoo_symbol', this.value)"></td>
        <td><input class="input" value="${p.platform||""}" onchange="quickUpdate(${p.id}, 'platform', this.value)"></td>
        <td>${p.pocket}</td>
        <td><input class="input" type="number" step="0.0001" value="${p.quantity||0}" onchange="quickUpdate(${p.id}, 'quantity', this.value)"></td>
        <td><input class="input" type="number" step="0.0001" value="${p.avg_cost||0}" onchange="quickUpdate(${p.id}, 'avg_cost', this.value)"></td>
        <td><input class="input" type="number" step="0.0001" value="${p.current_price||0}" onchange="quickUpdate(${p.id}, 'current_price', this.value)"></td>
        <td>${euro(p.current_value)}</td>
        <td><span class="pill ${p.pl>=0?'green':'red'}">${euro(p.pl)}</span></td>
        <td>${pct(p.current_weight)}</td>
        <td>${num(p.risk_score)}/10</td>
        <td><span class="pill gold">${p.auto_decision}</span></td>
        <td><button class="btn danger" onclick="deletePosition(${p.id})">Supprimer</button></td>
      </tr>`).join("")}</tbody>`;
}

function renderAddForm(){
  document.getElementById("addForm").innerHTML = `
    <input class="input" id="newProduct" placeholder="Produit">
    <input class="input" id="newYahoo" placeholder="Yahoo Symbol ex: AAPL">
    <input class="input" id="newPlatform" placeholder="Plateforme" value="Bourse Direct">
    <input class="input" id="newPocket" placeholder="Poche" value="Poche investie">
    <input class="input" id="newAsset" placeholder="Classe" value="Actions importées">
    <input class="input" id="newCurrency" placeholder="Devise" value="EUR">
    <input class="input" id="newQty" type="number" step="0.0001" placeholder="Quantité">
    <input class="input" id="newAvg" type="number" step="0.0001" placeholder="PRU">
    <input class="input" id="newPrice" type="number" step="0.0001" placeholder="Prix actuel">
    <button class="btn primary" onclick="addPosition()">Créer</button>`;
}

async function positionPayloadFromExisting(id, patch={}){
  const p = state.positions.find(x=>x.id===id);
  const payload = {
    pocket:p.pocket, asset_class:p.asset_class, subclass:p.subclass, product:p.product, isin:p.isin,
    ticker:p.ticker, yahoo_symbol:p.yahoo_symbol, currency:p.currency, platform:p.platform, provider:p.provider,
    status:p.status, target_amount:p.target_amount, target_price:p.target_price, target_quantity:p.target_quantity,
    quantity:p.quantity, avg_cost:p.avg_cost, current_price:p.current_price, prudent_yield:p.prudent_yield,
    central_yield:p.central_yield, high_yield:p.high_yield, distribution_frequency:p.distribution_frequency,
    expected_cashflow:p.expected_cashflow, thesis:p.thesis, main_risk:p.main_risk, credit_risk:p.credit_risk,
    liquidity_risk:p.liquidity_risk, fx_risk:p.fx_risk, complexity_risk:p.complexity_risk, drawdown_risk:p.drawdown_risk,
    risk_score:p.risk_score, horizon:p.horizon, conviction:p.conviction, pilot_status:p.pilot_status,
    reinforce_trigger:p.reinforce_trigger, reduce_trigger:p.reduce_trigger, comment:p.comment,
    phase_now:p.phase_now, phase_m1:p.phase_m1, phase_m2:p.phase_m2, execution_status:p.execution_status
  };
  return {...payload, ...patch};
}

async function quickUpdate(id, field, value){
  const numeric = ["quantity","avg_cost","current_price","target_amount","target_price","target_quantity"];
  const patch = {};
  patch[field] = numeric.includes(field) ? Number(value||0) : value;
  const payload = await positionPayloadFromExisting(id, patch);
  await fetch(`/api/positions/${id}`, {method:"PUT", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
  await load();
}

async function addPosition(){
  const qty = Number(document.getElementById("newQty").value || 0);
  const price = Number(document.getElementById("newPrice").value || 0);
  const payload = {
    product: document.getElementById("newProduct").value,
    yahoo_symbol: document.getElementById("newYahoo").value,
    platform: document.getElementById("newPlatform").value,
    pocket: document.getElementById("newPocket").value,
    asset_class: document.getElementById("newAsset").value,
    currency: document.getElementById("newCurrency").value,
    quantity: qty,
    avg_cost: Number(document.getElementById("newAvg").value || price),
    current_price: price,
    target_amount: qty * price,
    target_price: price,
    target_quantity: qty,
    risk_score: 6,
    pilot_status: "À revoir",
    thesis: "Ajout manuel",
    main_risk: "À qualifier"
  };
  await fetch("/api/positions", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
  document.getElementById("addForm").classList.add("hidden");
  await load();
}

async function deletePosition(id){
  if(!confirm("Supprimer cette ligne ?")) return;
  await fetch(`/api/positions/${id}`, {method:"DELETE"});
  await load();
}

async function refreshPrices(){
  const res = await fetch("/api/prices/refresh", {method:"POST"});
  const data = await res.json();
  document.getElementById("refreshResult").innerHTML = `${data.updated.length} prix mis à jour, ${data.failed.length} échecs.`;
  await load();
}

async function importFile(){
  const file = document.getElementById("bdFile").files[0];
  if(!file){ alert("Choisis un fichier."); return; }
  const form = new FormData();
  form.append("file", file);
  const res = await fetch("/api/import/bourse-direct", {method:"POST", body:form});
  const data = await res.json();
  document.getElementById("importResult").innerHTML = data.message || JSON.stringify(data);
  await load();
}

async function createSnapshot(){
  const month = prompt("Mois du snapshot, ex: 2026-05", new Date().toISOString().slice(0,7));
  if(!month) return;
  await fetch("/api/snapshots", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({month, comment:"Snapshot manuel"})});
  await load();
}

function renderExecution(){
  const labels = [["Maintenant","now"],["1er mois prochain","m1"],["1er mois suivant","m2"]];
  document.getElementById("executionCards").innerHTML = labels.map(([title,key])=>`
    <div class="execution-card"><h3>${title}</h3>
    ${(state.execution[key]||[]).map(x=>`<div class="execution-line"><span>${x.product}</span><strong>${euro(x.amount)}</strong></div>`).join("")}
    </div>`).join("");
}

function renderCashflow(){
  document.getElementById("cashflowSummary").innerHTML = `
    <div class="kpi"><div class="kpi-label">Cash-flow annuel attendu</div><div class="kpi-value">${euro(state.kpis.cashflow_annual)}</div><div class="kpi-sub">${euro(state.kpis.cashflow_monthly)} / mois lissé</div></div>
    <p class="muted">Attention : rendement économique et cash distribué ne sont pas identiques. Les lignes capitalisantes augmentent la valeur mais ne paient pas de cash.</p>`;
}

function renderRiskHeatmap(){
  const cols = ["credit_risk","liquidity_risk","fx_risk","complexity_risk","drawdown_risk"];
  const names = ["Crédit","Liquidité","Devise","Complexité","Drawdown"];
  let html = `<div class="risk-grid"><div></div>${names.map(n=>`<div class="muted">${n}</div>`).join("")}`;
  state.positions.forEach(p=>{
    html += `<div class="risk-name">${p.product}</div>`;
    cols.forEach(c=>{
      const v = Number(p[c]||0);
      const color = v < 3 ? "#54D39A" : v < 6 ? "#D1B36F" : "#EF6B73";
      html += `<div class="risk-cell" style="background:${color}">${num(v)}</div>`;
    });
  });
  html += `</div>`;
  document.getElementById("riskHeatmap").innerHTML = html;
}

function renderSnapshots(){
  document.getElementById("snapshotTable").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Mois</th><th>Total</th><th>Investi</th><th>Sécurité</th><th>Réserve</th><th>Commentaire</th></tr></thead><tbody>
  ${state.snapshots.map(s=>`<tr><td>${s.month}</td><td>${euro(s.total_value)}</td><td>${euro(s.invested_value)}</td><td>${euro(s.security_value)}</td><td>${euro(s.reserve_value)}</td><td>${s.comment||""}</td></tr>`).join("")}
  </tbody></table></div>`;
}

function renderDecisions(){
  document.getElementById("decisionsTable").innerHTML = `<thead><tr><th>Produit</th><th>Auto</th><th>Statut</th><th>Renforcer si</th><th>Réduire si</th><th>Risque principal</th></tr></thead><tbody>
  ${state.positions.map(p=>`<tr><td>${p.product}</td><td><span class="pill gold">${p.auto_decision}</span></td><td>${p.pilot_status}</td><td>${p.reinforce_trigger||""}</td><td>${p.reduce_trigger||""}</td><td>${p.main_risk||""}</td></tr>`).join("")}
  </tbody>`;
}

function renderSettings(){
  document.getElementById("settingsBox").innerHTML = Object.entries(state.settings).map(([k,v])=>`
    <div class="execution-line"><span>${k}</span><strong>${v}</strong></div>`).join("");
}

function renderScenario(){
  if(!state) return;
  const shocks = {
    gold:Number(document.getElementById("shockGold").value||0),
    clo:Number(document.getElementById("shockClo").value||0),
    hy:Number(document.getElementById("shockHy").value||0),
    infra:Number(document.getElementById("shockInfra").value||0),
    def:Number(document.getElementById("shockDef").value||0),
  };
  let after = 0;
  state.positions.forEach(p=>{
    let s = shocks.def;
    const txt = `${p.asset_class} ${p.subclass}`.toLowerCase();
    if(txt.includes("or")) s = shocks.gold;
    else if(txt.includes("clo")) s = shocks.clo;
    else if(txt.includes("yield")) s = shocks.hy;
    else if(txt.includes("infra")) s = shocks.infra;
    after += p.current_value * (1 + s/100);
  });
  const diff = after - state.kpis.total_current;
  document.getElementById("scenarioResult").innerHTML = `Valeur simulée : ${euro(after)} <span class="${diff>=0?'pill green':'pill red'}">${diff>=0?'+':''}${euro(diff)}</span>`;
}
