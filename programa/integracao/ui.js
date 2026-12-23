'use strict';
const labels={contratos:['Contrato entre motores','ECO Python → JSON → conversor Node · fixture numérica autoral'],grafo:['Grafo e cascata','Dependências e bloqueios do corredor fixo'],provas:['Ponte de Provas','Escolha um cenário autorizado, sem código arbitrário'],recibos:['Recibos e hashes','Evidência íntegra e exportável'],evidencia:['Evidência e limites','Distinção entre preview, execução e homologação']};
document.querySelectorAll('[data-tab]').forEach(b=>b.addEventListener('click',()=>{const key=b.dataset.tab;if(!labels[key])return;document.querySelectorAll('.view').forEach(s=>s.hidden=s.id!=='view-'+key);document.querySelectorAll('.tab,.sidebtn').forEach(k=>{k.classList.toggle('active',k.dataset.tab===key);k.setAttribute('aria-current',k.dataset.tab===key?'page':'false')});document.getElementById('page-title').textContent=labels[key][0];document.getElementById('page-subtitle').textContent=labels[key][1]}));

const $=id=>document.getElementById(id);let current=null,ready=false;
function notice(el,text,state){el.textContent=text;el.className="notice "+state}
function graph(steps){for(const [key,id] of [['eco','node-eco'],['contract','node-schema'],['node','node-node']]){$(id).classList.remove('done','blocked');if(steps[key]==='passed')$(id).classList.add('done');else if(steps[key])$(id).classList.add('blocked')}}
function show(r){current=r;const ok=r.state==='fixture_passed';
 notice($('result'),ok?'Prova real concluída: média '+r.result.consumer.mean_cm+' cm. Candidato, sem promoção.':'Abstenção: '+r.error+'. Resultado anterior preservado: '+(r.rollback_preserved?'sim':'não'),ok?'ok':'error');
 $('raw-result').textContent=JSON.stringify(r.result||{error:r.error,steps:r.steps},null,2);
 $('receipt').textContent=JSON.stringify(r,null,2);$('export').disabled=false;
 $('inspection').textContent=ok?'Fixture real aprovada; PACTO continua candidato sem prova de produção.':'Bloqueio da fixture; nenhuma promoção.';
 notice($('cascade'),Object.entries(r.steps).map(([k,v])=>k+': '+v).join(' • '),ok?'ok':'error');graph(r.steps);
 notice($('evidence-status'),ok?'Execução real local desta fixture. SHA do recibo: '+r.receipt_sha256:'Contraprova real local: '+r.error+'. Origem do candidato anterior não alterada.',ok?'ok':'error');
}
async function connect(){
 try{const res=await fetch('/api/contract',{cache:'no-store'});if(!res.ok)throw Error();const info=await res.json();if(info.mode!=='fixture_only'||info.contract.schema!=='newapi.eco.bridge/1')throw Error();
 ready=true;$('run').disabled=false;$('connection').className='tag ok';$('connection').textContent='Servidor local · fixture real';$('static-state').textContent=info.pacto.state==='abstain'?'Abstenção':'Candidata';$('inspection').textContent='Contrato SHA256: '+info.contract_sha256.slice(0,16)+'… · PACTO estático '+info.pacto.state;
 $('evidence-status').textContent='Servidor local verificado; ainda não houve execução nesta sessão.';document.querySelector('.top-meta a').href='https://github.com/douglascorreacavasso/New-API';
 notice($('result'),'Escolha o cenário e execute a fixture autorizada. Sem promoção automática.','');
 }catch(e){ready=false;$('run').disabled=true;$('connection').textContent='Prévia · servidor não iniciado';}
}
$('fixture-form').addEventListener('submit',async e=>{e.preventDefault();if(!ready)return;
 const raw=$('sample').value.split(',');const values=raw.map(s=>Number(s.trim()));
 if(raw.some(s=>!s.trim())||values.some(x=>!Number.isFinite(x))||values.length>64){notice($('result'),'Entrada inválida: forneça números finitos separados por vírgula.','error');return;}
 $('run').disabled=true;notice($('result'),'Executando corredor fixo…','');
 try{const res=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({values,scenario:$('scenario').value})});const j=await res.json();if(!res.ok||!j.receipt_sha256)throw Error();show(j)}catch(e){notice($('result'),'Falha de comunicação; sem prova ou promoção.','error')}finally{$('run').disabled=!ready}
});
$('clear').addEventListener('click',()=>{current=null;notice($('result'),'Visualização limpa; estado candidato do servidor não alterado.','');$('raw-result').textContent='Nenhum resultado exibido.';$('receipt').textContent='Nenhum recibo exibido.';$('export').disabled=true;graph({});});
$('export').addEventListener('click',()=>{if(!current)return;const url=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='integration-receipt.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
connect();