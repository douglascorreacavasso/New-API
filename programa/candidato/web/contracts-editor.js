'use strict';
(()=> {
 const $=x=>document.getElementById(x);let token='',loaded=null,lastClient=null,lastEvents=null;
 const show=(id,x)=>$(id).textContent=JSON.stringify(x,null,2);
 const notice=(x,bad=false)=>{$('notice').textContent=x;$('notice').dataset.error=String(bad)};
 async function request(path,body=null,raw=false){
  if(!token)throw Error('Conecte o token local.');
  const r=await fetch('/api/contracts-editor'+path,{method:body===null?'GET':'POST',headers:{Authorization:'Bearer '+token,...(body===null?{}:{'Content-Type':'application/json'})},body:body===null?undefined:raw?body:JSON.stringify(body),cache:'no-store',credentials:'omit'});
  const x=await r.json();if(!r.ok)throw Error(x?.error?.message||'Falha local.');return x;
 }
 const bind=(id,fn)=>$(id).addEventListener('click',async()=>{try{await fn()}catch(e){notice(e.message||'Falha.',true)}});
 const id=()=>$('contract-id').value.trim(),rev=()=>Number($('revision').value);
 function operationOptions(doc){const arr=[];for(const methods of Object.values(doc.paths||{}))for(const op of Object.values(methods))if(typeof op.operationId==='string')arr.push(op.operationId);$('operation').replaceChildren();for(const k of arr){const o=document.createElement('option');o.value=k;o.textContent=k;$('operation').append(o)}}
 async function history(){loaded=await request('');show('history',loaded.contracts);}
 function download(name,text,type){const a=document.createElement('a'),u=URL.createObjectURL(new Blob([text],{type}));a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
 bind('connect',async()=>{token=$('editor-token').value;try{await history();$('connection').textContent='Conectado · sessão local';$('editor-token').value='';$('contract-text').value=JSON.stringify(loaded.fixture,null,2);operationOptions(loaded.fixture);notice('Editor habilitado.')}catch(e){token='';$('connection').textContent='Desconectado';throw e}});
 bind('load-fixture',()=>{if(!loaded)throw Error('Conecte primeiro.');$('contract-text').value=JSON.stringify(loaded.fixture,null,2);operationOptions(loaded.fixture);notice('Exemplo sintético carregado.')});
 bind('refresh',async()=>{await history();notice('Histórico atualizado.')});
 bind('commit',async()=>{
   // Preserve raw editor JSON for native duplicate-key and strict decoding.
   const raw='{"contract_id":'+JSON.stringify(id())+',"expected_revision":'+JSON.stringify(Number($('expected').value))+',"contract":'+$('contract-text').value+'}';
   const r=await request('/commit',raw,true);
   show('commit-result',r);$('expected').value=r.record.revision;$('revision').value=r.record.revision;$('diff-to').value=r.record.revision;await history();
   const v=await request('/contracts/'+encodeURIComponent(id())+'/versions/'+r.record.revision);operationOptions(v.contract);notice(r.unchanged?'Sem alteração; versão preservada.':'Revisão '+r.record.revision+' salva.');
 });
 bind('load-version',async()=>{const r=await request('/contracts/'+encodeURIComponent(id())+'/versions/'+rev());$('contract-text').value=JSON.stringify(r.contract,null,2);operationOptions(r.contract);show('commit-result',{revision:r.revision,sha256:r.sha256,semantic_version:r.semantic_version});notice('Revisão imutável '+r.revision+' lida; revisão esperada não alterada.')});
 bind('diff',async()=>{show('diff-result',await request('/diff',{contract_id:id(),from_revision:Number($('diff-from').value),to_revision:Number($('diff-to').value)}));notice('Diferenças calculadas localmente.')});
 bind('generate',async()=>{const r=await request('/generate',{contract_id:id(),revision:rev(),language:'python'});lastClient=r;$('source').value=r.source;$('download').disabled=false;show('generate-result',{record:r.record,client_sha256:r.client_sha256,network_execution:r.network_execution});notice('Cliente gerado da revisão '+r.record.revision+'.')});
 bind('download',()=>{if(!lastClient)throw Error('Gere o cliente.');download('cliente-local-r'+lastClient.record.revision+'.py',lastClient.source,'text/x-python')});
 bind('validate',async()=>{const raw='{"contract_id":'+JSON.stringify(id())+',"revision":'+JSON.stringify(rev())+',"operation":'+JSON.stringify($('operation').value)+',"input":'+$('input-json').value+',"response":'+$('response-json').value+'}';show('validate-result',await request('/validate',raw,true));notice('Caso sintético validado; nenhum serviço chamado.')});
 bind('events',async()=>{lastEvents=await request('/experience');show('experience',lastEvents);$('events-download').disabled=false;notice('Experiência técnica da sessão consultada.')});
 bind('events-download',()=>{if(!lastEvents)throw Error('Consulte primeiro.');download('forja-experiencia-sintetica.json',JSON.stringify(lastEvents,null,2),'application/json')});
})();
