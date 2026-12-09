PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BalanceSim</title><style>
body{font-family:system-ui,sans-serif;max-width:820px;margin:22px auto;padding:0 14px;background:#0f1320;color:#e8ecf6}
h1{margin:0 0 2px;font-size:22px}h2{font-size:15px;margin:0 0 8px}
small{color:#8b95ad}.card{background:#171d2e;border-radius:12px;padding:14px;margin:12px 0;box-shadow:0 1px 4px #0006}
input{padding:7px;border:1px solid #2b3550;border-radius:7px;background:#0f1320;color:#e8ecf6;box-sizing:border-box;width:100%}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:5px 6px;border-bottom:1px solid #232c44;text-align:left}
th{color:#8b95ad;font-weight:500}
button{padding:8px 13px;border:0;border-radius:7px;background:#4a6cf7;color:#fff;cursor:pointer;margin:6px 6px 0 0}
button.alt{background:#2b3550}
.kpis{display:flex;gap:10px;flex-wrap:wrap}.kpi{background:#0f1320;border-radius:9px;padding:9px 12px;min-width:120px}
.kpi b{display:block;font-size:19px}.kpi span{color:#8b95ad;font-size:12px}
.bar{height:14px;background:#4a6cf7;border-radius:3px;min-width:2px}
.barwrap{background:#0f1320;border-radius:3px}
#msg{color:#ff8a7a;min-height:1.2em;margin-top:6px}
</style></head><body>
<h1>BalanceSim</h1><small>Monte Carlo balance simulator for weighted payout tables. Synthetic demo, AI-assisted project.</small>

<div class="card"><h2>Payout table</h2>
<table id="tbl"><thead><tr><th>Symbol</th><th>Weight</th><th>Payout</th><th></th></tr></thead><tbody></tbody></table>
<button class="alt" id="add">+ Add symbol</button>
<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
<div style="flex:1;min-width:110px"><small>Spin cost</small><input id="cost" type="number" value="1" step="0.1" min="0.1"></div>
<div style="flex:1;min-width:110px"><small>Trials</small><input id="trials" type="number" value="50000" min="100" max="200000"></div>
<div style="flex:1;min-width:110px"><small>Seed</small><input id="seed" type="number" value="7"></div>
<div style="flex:1;min-width:110px"><small>Target RTP</small><input id="target" type="number" value="0.94" step="0.01" min="0.01"></div>
</div>
<button id="run">Simulate</button><button class="alt" id="tune">Tune to target RTP</button>
<div id="msg"></div></div>

<div class="card" id="out" style="display:none"><h2>Results</h2><div class="kpis" id="kpis"></div>
<div style="margin-top:12px"><small>RTP contribution by symbol</small><div id="contrib"></div></div>
<div style="margin-top:12px"><small>Payout histogram (observed)</small><div id="hist"></div></div>
<table style="margin-top:12px" id="per"><thead><tr><th>Symbol</th><th>Payout</th><th>Hits</th><th>Observed</th><th>Expected</th><th>RTP share</th></tr></thead><tbody></tbody></table>
</div>
<script>
const rows=[["Cherry",45,0],["Lemon",25,0.2],["Bell",18,1],["Seven",10,3],["Jackpot",2,15]];
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const msg=t=>document.getElementById('msg').textContent=t||'';
function draw(){document.querySelector('#tbl tbody').innerHTML=rows.map((r,i)=>
'<tr><td><input data-i="'+i+'" data-k="name" value="'+esc(r[0])+'"></td>'+
'<td><input data-i="'+i+'" data-k="weight" type="number" step="0.1" min="0.1" value="'+r[1]+'"></td>'+
'<td><input data-i="'+i+'" data-k="payout" type="number" step="0.1" min="0" value="'+r[2]+'"></td>'+
'<td><button class="alt" data-del="'+i+'">x</button></td></tr>').join('')}
draw();
document.querySelector('#tbl').oninput=e=>{const i=+e.target.dataset.i,k=e.target.dataset.k;if(!isNaN(i)&&k)rows[i][k==='name'?'0':k==='weight'?'1':'2']=k==='name'?e.target.value:+e.target.value};
document.querySelector('#tbl').onclick=e=>{if(e.target.dataset.del!==undefined){rows.splice(+e.target.dataset.del,1);draw()}};
document.getElementById('add').onclick=()=>{rows.push(["Symbol"+(rows.length+1),5,1]);draw()};
const body=()=>({symbols:rows.map(r=>({name:r[0],weight:+r[1],payout:+r[2]})),cost:+cost.value,trials:+trials.value,seed:+seed.value});
const api=async(u,b)=>{const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});
const j=await r.json();if(!r.ok)throw new Error(j.error);return j};
const pct=x=>(x*100).toFixed(2)+'%';
function show(d){document.getElementById('out').style.display='';
document.getElementById('kpis').innerHTML=[['RTP',pct(d.rtp)],['Analytic RTP',pct(d.analytic.rtp)],['Hit rate',pct(d.hit_frequency)],
['Std dev',d.std_dev],['95% CI',pct(d.rtp_ci95[0])+' - '+pct(d.rtp_ci95[1])],['Max win',d.max_win]]
.map(k=>'<div class="kpi"><b>'+k[1]+'</b><span>'+k[0]+'</span></div>').join('');
const mx=Math.max(...d.symbols.map(s=>s.rtp_contribution),0.0001);
document.getElementById('contrib').innerHTML=d.symbols.map(s=>'<div style="display:flex;align-items:center;gap:8px;margin:3px 0"><span style="width:70px;font-size:12px">'+esc(s.name)+'</span><div class="barwrap" style="flex:1"><div class="bar" style="width:'+(100*s.rtp_contribution/mx)+'%"></div></div><small>'+pct(s.rtp_contribution)+'</small></div>').join('');
const mh=Math.max(...d.payout_histogram.map(h=>h.count),1);
document.getElementById('hist').innerHTML=d.payout_histogram.map(h=>'<div style="display:flex;align-items:center;gap:8px;margin:3px 0"><span style="width:70px;font-size:12px">x'+h.payout+'</span><div class="barwrap" style="flex:1"><div class="bar" style="width:'+(100*h.count/mh)+'%;background:#39c58a"></div></div><small>'+h.count+'</small></div>').join('');
document.querySelector('#per tbody').innerHTML=d.symbols.map(s=>'<tr><td>'+esc(s.name)+'</td><td>'+s.payout+'</td><td>'+s.hits+'</td><td>'+pct(s.observed_share)+'</td><td>'+pct(s.expected_share)+'</td><td>'+pct(s.rtp_contribution)+'</td></tr>').join('')}
document.getElementById('run').onclick=async()=>{msg();try{show(await api('/api/simulate',body()))}catch(e){msg(e.message)}};
document.getElementById('tune').onclick=async()=>{msg();try{const d=await api('/api/tune',Object.assign(body(),{target_rtp:+target.value}));
rows.length=0;d.weights.forEach(w=>rows.push([w.name,w.weight,w.payout]));draw();
msg('Tuned '+d.tuned_symbol+' weight to reach '+pct(d.achieved_rtp)+' RTP. Re-run the simulation to check it.');}catch(e){msg(e.message)}};
</script></body></html>"""
