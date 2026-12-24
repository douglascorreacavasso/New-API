'use strict';
const screens=[
 ['inicio','Início','Operacional','Bancada local para consultar operações e acompanhar trabalhos reais.'],
 ['fontes','Nova fonte','Limitada','Selecione uma operação instalada. Não há importação de tráfego, redes externas ou executáveis.'],
 ['observar','Observar','Limitada','Consulte apenas os eventos da própria bancada. Não altera o proxy nem captura requisições de terceiros.'],
 ['rotas','Rotas','Operacional','Veja o catálogo validado que este servidor declara e os contratos de entrada.'],
 ['contrato','Contrato','Somente leitura','Visualize e exporte a especificação OpenAPI servida nesta execução.'],
 ['versoes','Versões','Limitada','Compare revisões de trabalhos observadas nesta sessão. Edição/bump de versões da API não incluídos.'],
 ['testes','Testes','Limitada','Valide JSON local e obtenha o resultado do trabalho real. Não é uma bateria automática de homologação.'],
 ['simulador','Simulador','Limitada','Execute somente operações declaradas como não mutáveis. Nenhum endpoint de terceiros é imitado.'],
 ['acesso','Acesso','Operacional','Conecte-se a este servidor com o token mostrado pelo iniciador. Não cole tokens de serviços externos.'],
 ['gerar','Gerar código','Limitada','Baixe um cliente Python mínimo a partir do contrato local. Nenhuma publicação ou execução automática.'],
 ['manual','Manual','Operacional','Veja o fluxo de operação, limites e recuperação.'],
 ['monitor','Monitor','Operacional','Atualize eventos reais e consulte o estado do último trabalho acompanhado.'],
 ['universal','Universal','Limitada','Examine as peças registradas neste núcleo. O catálogo não é uma ponte para outros aplicativos.'],
 ['grafo','Grafo','Limitada','Navegue pelas ligações observadas entre operações e trabalhos nesta sessão. Sem aprendizado ou validação de causalidade.'],
 ['config','Configurações','Limitada','Preferências em memória desta sessão. Porta, autenticação e permissões são definidos pelo servidor.'],
 ['ajuda','Ajuda F1','Operacional','Respostas rápidas da versão candidata.'],
 ['entrega','Entrega','Limitada','Prepare um pacote JSON de evidências locais deliberadamente selecionadas. Nenhum instalador é construído aqui.']
];
const $=id=>document.getElementById(id), box=$('workspace'), nav=$('nav');
let token='',generation=0,connected=false,ops=[],events=[],contract=null,view='inicio',activeID='',polling=false,busy=false,pollMs=900;
const jobs=new Map(), history=new Map();
const active=()=>jobs.get(activeID);
const ended=s=>['completed','failed','cancelled','rolled_back'].includes(s);
const validID=id=>typeof id==='string'&&/^[A-Za-z0-9_-]{4,128}$/.test(id);
const label={queued:'Na fila',running:'Em execução',completed:'Concluído',failed:'Falhou',cancelled:'Cancelado',rolled_back:'Revertido'};
function el(tag,txt,cls){const node=document.createElement(tag);if(txt!==undefined)node.textContent=String(txt);if(cls)node.className=cls;return node}
function msg(text,error=false){const n=$('notice');n.textContent=text;n.hidden=!text;n.dataset.error=String(error)}
function status(){ $('connection').textContent=connected?'● Sessão autenticada':'● Desconectado' }
function panel(title){const n=el('section',undefined,'panel');n.append(el('h2',title));box.append(n);return n}
function line(p,title,description){const n=el('article',undefined,'row');n.append(el('strong',title));if(description)n.append(el('small',description));p.append(n);return n}
function card(target,title,details){const n=el('div',undefined,'tile');n.append(el('strong',title),el('span',details));target.append(n)}
function actions(p){const n=el('div',undefined,'actions');p.append(n);return n}
function button(p,title,fn,{id,cls,disabled=false}={}){const b=el('button',title,cls);b.type='button';b.disabled=disabled;if(id)b.id=id;b.onclick=()=>safe(fn);p.append(b);return b}
function field(p,title,id,tag='input',opts={}){const l=el('label',title);l.htmlFor=id;const c=el(tag);c.id=id;Object.assign(c,opts);p.append(l,c);return c}
function pre(p,data,id){const node=el('pre',typeof data==='string'?data:JSON.stringify(data,null,2));if(id)node.id=id;p.append(node);return node}
function option(p,key,title){const o=el('option',title);o.value=key;p.append(o)}
function chips(s){return el('span',s,'tag')}
function bridge(p,title,slug){const a=el('a',title);a.href='#'+slug;p.append(a)}
function safe(fn){try{Promise.resolve(fn()).catch(e=>msg(e.message,true))}catch(e){msg(e.message,true)}}
function snapshot(){return {operations:ops.length,events:events.length,jobs:jobs.size}}
function disconnect(){generation++;token='';connected=false;ops=[];contract=null;events=[];jobs.clear();history.clear();activeID='';status()}
async function request(path,options={}){
 const mine=generation, headers={Accept:'application/json'};if(token)headers.Authorization='Bearer '+token;
 if(options.data!==undefined)headers['Content-Type']='application/json';
 const response=await fetch(path,{credentials:'same-origin',cache:'no-store',redirect:'error',method:options.method||'GET',headers,signal:AbortSignal.timeout(10000),...(options.data===undefined?{}:{body:JSON.stringify(options.data)})});
 const content=await response.json().catch(()=>null);
 if(mine!==generation)throw Error('A sessão mudou. Refaça a consulta.');
 if(!response.ok)throw Error(content?.error?.message||('Falha HTTP '+response.status));
 return content;
}
async function getOps(){const r=await request('/api/capabilities');if(!Array.isArray(r?.operations))throw Error('Catálogo fora do contrato.');ops=r.operations}
async function getEvents(){const r=await request('/api/events');if(!Array.isArray(r?.events))throw Error('Eventos fora do contrato.');events=r.events}
async function getContract(){const r=await request('/openapi.json');if(!r?.paths)throw Error('Documento OpenAPI fora do contrato.');contract=r}
function record(job){
 if(!validID(job?.id)||typeof job?.status!=='string'||!Number.isSafeInteger(job.revision))throw Error('Trabalho fora do contrato.');
 const current=jobs.get(job.id);if(current&&current.revision>job.revision)return current;
 jobs.set(job.id,job);
 const entries=history.get(job.id)||[];if(!entries.length||entries.at(-1).revision!==job.revision||entries.at(-1).status!==job.status){entries.push({revision:job.revision,status:job.status});history.set(job.id,entries.slice(-32))}
 if(jobs.size>100){const first=jobs.keys().next().value;jobs.delete(first);history.delete(first)}return job;
}
async function inspect(id){if(!validID(id))throw Error('Informe um ID de trabalho válido.');const job=record(await request('/api/jobs/'+encodeURIComponent(id)));activeID=id;return job}
async function start(operation,input,onlyRead){
 if(busy)return;const descriptor=ops.find(o=>o.id===operation);
 if(!descriptor)throw Error('Selecione uma operação declarada.');
 if(onlyRead&&descriptor.mutates!==false)throw Error('Esta tela só aceita operações sem mutação.');
 busy=true;try{const job=record(await request('/api/jobs',{method:'POST',data:{operation,input}}));activeID=job.id;render(false);msg('Trabalho aceito pelo servidor. Aguarde o estado final.')}finally{busy=false}
}
async function transition(kind){if(busy)return;const j=active();if(!j)throw Error('Nenhum trabalho selecionado.');
 if(kind==='rollback'&&!confirm('Enviar pedido de reversão para '+j.id+'?'))return;
 if(kind==='cancel'&&!confirm('Solicitar cancelamento de '+j.id+'?'))return;
 busy=true;try{const req='/api/jobs/'+encodeURIComponent(j.id);const next=record(await request(req+(kind==='rollback'?'/rollback':''),kind==='rollback'?{method:'POST',data:{}}:{method:'DELETE'}));render(false);msg('Servidor retornou: '+(label[next.status]||next.status)+'.')}finally{busy=false}
}
function download(data,name,type='application/json'){const payload=typeof data==='string'?data:JSON.stringify(data,null,2);const blob=URL.createObjectURL(new Blob([payload],{type}));const a=el('a');a.href=blob;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(blob),1000)}
function needs(p){if(connected)return false;p.append(el('p','É preciso conectar a sessão local.','muted'));bridge(p,'Abrir tela de acesso →','acesso');return true}
function parseInput(text){try{const data=JSON.parse(text);if(!data||Array.isArray(data)||typeof data!=='object')throw Error();return data}catch{throw Error('A entrada deve ser um objeto JSON válido.')}}
function schemaOf(o){return o?.schema||{}}
function exampleFor(schema){const d={};for(const k of schema.required||[]){const v=schema.properties?.[k]||{};d[k]=v.default??v.enum?.[0]??({integer:v.minimum??0,number:v.minimum??0,boolean:false,array:[],object:{}}[v.type]??'')}return d}
function jobSummary(p,{buttons=true}={}){
 const j=active(); if(!j){p.append(el('p','Nenhum trabalho selecionado nesta sessão.','muted'));return}
 const info=line(p,j.operation||'Trabalho',j.id+' · revisão '+j.revision);const state=chips(label[j.status]||j.status);state.id='job-state';info.append(state);
 if(j.result!==undefined||j.error!==undefined)pre(p,j.result??j.error,'job-result');
 if(buttons){const a=actions(p);button(a,'Atualizar',async()=>{await inspect(j.id);render(false)},{id:'refresh-job'});button(a,'Cancelar',()=>transition('cancel'),{id:'cancel-job',cls:'danger',disabled:ended(j.status)});const m=ops.find(o=>o.id===j.operation);button(a,'Reverter',()=>transition('rollback'),{id:'rollback-job',cls:'danger',disabled:j.status!=='completed'||m?.mutates!==true})}
}
function runner(title,onlyRead=false){
 const p=panel(title);if(needs(p))return;
 const available=ops.filter(o=>!onlyRead||o.mutates===false);if(!available.length){p.append(el('p','Nenhuma operação compatível foi registrada.'));return}
 const select=field(p,'Operação local','operation','select');
 for(const o of available)option(select,o.id,o.id+' · '+(o.summary||''));
 const hint=el('p',undefined,'muted');p.append(hint);
 const editor=field(p,'Entrada JSON','job-input','textarea',{spellcheck:false});
 const reset=()=>{const o=available.find(x=>x.id===select.value);hint.textContent=o?.mutates?'Altera o estado local. Revise a entrada e confirme.':'Operação sem escrita declarada pelo servidor.';editor.value=JSON.stringify(exampleFor(schemaOf(o)),null,2)};
 select.onchange=reset;reset();
 const a=actions(p);button(a,'Validar JSON',()=>{parseInput(editor.value);msg('Sintaxe válida. O servidor ainda valida o contrato e as permissões.')},{id:'validate-input'});
 button(a,'Enviar trabalho',()=>{const data=parseInput(editor.value),o=available.find(x=>x.id===select.value);if(o?.mutates&&!confirm('Confirmar alteração do estado local?'))return;return start(select.value,data,onlyRead)},{id:'send-job',cls:'primary'});
 const j=panel('Resultado confirmado pelo servidor');j.id='job-panel';jobSummary(j);
}
function showEvents(p){if(!events.length){p.append(el('p','Nenhum evento retornado pelo servidor.','muted'));return}for(const e of events.slice(-30).reverse())line(p,String(e.seq)+' · '+e.event,[e.operation,e.job_id].filter(Boolean).join(' · '));}
const handlers={
 inicio(){const p=panel('Seu espaço de trabalho');const g=el('div',undefined,'cards');p.append(g);const s=snapshot();card(g,connected?s.operations:'—','Operações declaradas');card(g,connected?s.jobs:'—','Trabalhos nesta sessão');card(g,connected?s.events:'—','Eventos recebidos');const q=panel('Próximo passo');if(!needs(q)){bridge(q,'Selecionar operação →','fontes');jobSummary(q,{buttons:false})}},
 fontes(){runner('Selecionar e executar uma operação')},
 observar(){const p=panel('Eventos do próprio servidor');if(needs(p))return;button(actions(p),'Consultar eventos',async()=>{await getEvents();render(false);msg('Eventos atualizados.')},{id:'refresh-events',cls:'primary'});showEvents(p)},
 rotas(){const p=panel('Operações registradas');if(needs(p))return;button(actions(p),'Atualizar catálogo',async()=>{await getOps();render(false);msg('Catálogo atualizado.')});for(const o of ops){const x=line(p,o.id,o.summary);x.append(el('span',o.mutates?'Escrita local · confirmação':'Somente leitura','tag '+(o.mutates?'mutates':'method')));const details=el('details');details.append(el('summary','Entrada e origem'));pre(details,{schema:schemaOf(o),provenance:o.provenance??null});x.append(details)}},
 contrato(){const p=panel('OpenAPI do servidor');if(needs(p))return;const a=actions(p);button(a,'Consultar OpenAPI',async()=>{await getContract();render(false);msg('Contrato lido do servidor.')},{id:'load-contract',cls:'primary'});button(a,'Baixar OpenAPI',()=>download(contract,'new-api-openapi.json'),{id:'export-contract',disabled:!contract});if(contract)pre(p,contract,'contract-json')},
 versoes(){const p=panel('Revisões observadas');if(needs(p))return;if(!history.size)p.append(el('p','Nenhuma revisão foi observada ainda.'));for(const [id,rows] of history){line(p,id,rows.map(x=>'r'+x.revision+' '+(label[x.status]||x.status)).join(' → '))}bridge(p,'Consultar trabalho →','monitor')},
 testes(){runner('Validação e execução verificável')},
 simulador(){runner('Execução sem mutação',true)},
 acesso(){const p=panel('Sessão local');const f=el('form');f.autocomplete='off';p.append(f);const input=field(f,'Token local','token','input',{type:'password',spellcheck:false,autocomplete:'off',maxLength:256,required:true});const b=el('button','Conectar','primary');b.id='connect';b.type='submit';actions(f).append(b);
 f.onsubmit=e=>{e.preventDefault();safe(async()=>{const t=input.value.trim();if(!t)throw Error('Informe o token do servidor.');input.value='';disconnect();token=t;b.disabled=true;try{await getOps();connected=true;status();render(false);msg('Sessão conectada. Catálogo confirmado pelo servidor.')}catch(err){disconnect();throw err}finally{b.disabled=false}})};
 button(actions(p),'Desconectar e limpar sessão',()=>{disconnect();render(false);msg('Token e dados da sessão removidos.')},{id:'disconnect',disabled:!connected});
 p.append(el('p','Não há armazenamento de token no navegador. Atualizar a página desconecta a sessão.','muted'))},
 gerar(){const p=panel('Cliente local Python · biblioteca padrão');if(needs(p))return;const text='import os, json, urllib.request\n\nbase = '+JSON.stringify(location.origin)+'  # URL loopback desta bancada\ntoken = os.environ["NEW_API_TOKEN"]\nrequest = urllib.request.Request(base + "/api/capabilities",\n    headers={"Authorization": "Bearer " + token})\nwith urllib.request.urlopen(request, timeout=5) as response:\n    print(json.dumps(json.load(response), indent=2))\n';pre(p,text);button(actions(p),'Baixar cliente mínimo',()=>download(text,'new_api_cliente.py','text/plain'));p.append(el('p','O código consulta o catálogo local. Não inclui seu token ou dados de sessão.','muted'))},
 manual(){const p=panel('Operar a bancada');for(const [a,b] of [['1 · Iniciar','Use o iniciador do candidato e copie o token para Acesso.'],['2 · Consultar','Confira as operações, contratos e tipos de entrada.'],['3 · Executar','Envie o JSON, confirme escritas e observe o estado retornado.'],['4 · Recuperar','Cancelar e reverter são pedidos ao servidor. Consulte a resposta e a nova revisão.'],['5 · Exportar','Revise os dados antes de baixar. O aplicativo não publica nada.']])line(p,a,b);bridge(p,'Abrir tela de acesso →','acesso')},
 monitor(){const p=panel('Identificar trabalho e consultar eventos');if(needs(p))return;const id=field(p,'ID de trabalho','job-id','input',{value:activeID,maxLength:128});const a=actions(p);
 button(a,'Consultar trabalho',async()=>{const job=await inspect(id.value.trim());render(false);msg('Servidor retornou: '+(label[job.status]||job.status)+'.')},{id:'load-job',cls:'primary'});button(a,'Consultar eventos',async()=>{await getEvents();render(false);msg('Eventos atualizados.')},{id:'monitor-events'});const j=panel('Estado do trabalho');j.id='job-panel';jobSummary(j);const q=panel('Eventos recentes');showEvents(q)},
 universal(){const p=panel('Peças declaradas no núcleo');if(needs(p))return;for(const o of ops)line(p,o.id,o.provenance==null?'Sem procedência declarada.':typeof o.provenance==='string'?o.provenance:JSON.stringify(o.provenance));p.append(el('p','Integrações externas e fusão automática estão fora desta versão.','muted'))},
 grafo(){const p=panel('Ligações de execução · operação → trabalho');if(needs(p))return;const unique=new Map();for(const e of events)if(e.operation&&validID(e.job_id))unique.set(e.operation+':'+e.job_id,[e.operation,e.job_id]);for(const j of jobs.values())unique.set(j.operation+':'+j.id,[j.operation,j.id]);if(!unique.size)p.append(el('p','Nenhuma ligação registrada. Consulte eventos ou execute uma operação.'));for(const [op,id] of unique.values()){const x=line(p,op,id);button(actions(x),'Consultar trabalho',async()=>{await inspect(id);location.hash='monitor'})}},
 config(){const p=panel('Preferências desta sessão');const n=field(p,'Consulta automática de trabalhos em andamento','poll','select');for(const [v,t] of [[900,'A cada 0,9 s'],[2500,'A cada 2,5 s'],[0,'Desligada']])option(n,String(v),t);n.value=String(pollMs);n.onchange=()=>{pollMs=Number(n.value);msg('Preferência desta sessão atualizada.')};p.append(el('p','O aplicativo não muda proxy, certificados, autorização do processo ou configurações de rede.','muted'));bridge(p,'Gerenciar sessão →','acesso')},
 ajuda(){const p=panel('Perguntas comuns');for(const [a,b] of [['Token inválido','Confirme o token mostrado pelo iniciador e a mesma origem.'],['O trabalho está na fila?','Na fila ainda não significa concluído. Use o Monitor.'],['Pode observar outro aplicativo?','Não. Esta versão observa somente seus próprios eventos.'],['Posso enviar o pacote?','O aplicativo produz um download local, depois de revisão.'],['E se uma tela for parcial?','O rótulo da tela informa a limitação. Não há emulação de resultado.']])line(p,a,b)},
 entrega(){const p=panel('Exportar resumo técnico · seleção manual');if(needs(p))return;const evidence={schema:'new-api.evidencia/1',operations:ops.map(o=>({id:o.id,mutates:o.mutates})),jobs:[...jobs.values()].map(({id,operation,status,revision})=>({id,operation,status,revision})),events:events.length};p.append(el('p','Somente metadados: sem token, entradas, conteúdo de eventos ou resultados completos.'));pre(p,evidence,'delivery-json');button(actions(p),'Baixar resumo revisado',()=>download(evidence,'new-api-evidencia.json'),{id:'export-delivery',cls:'primary'})}
};
function render(focus=true){
 const ix=screens.findIndex(s=>s[0]===view);const s=screens[ix<0?0:ix];view=s[0];$('number').textContent='TELA '+String((ix<0?0:ix)+1).padStart(2,'0')+' / 17';$('heading').textContent=s[1];$('scope').textContent=s[2];$('intro').textContent=s[3];document.title='Cria API · '+s[1];box.replaceChildren();
 for(const a of nav.children)a.setAttribute('aria-current',a.hash==='#'+view?'page':'false');
 handlers[view]();if(focus)$('stage').focus({preventScroll:true});
}
for(let i=0;i<screens.length;i++){let [key,name]=screens[i];const a=el('a');a.href='#'+key;a.append(el('span',String(i+1).padStart(2,'0')),el('b',name));nav.append(a)}
$('access').onclick=()=>{location.hash='acesso'};
$('menu').onclick=()=>{const next=nav.dataset.open!=='true';nav.dataset.open=String(next);$('menu').setAttribute('aria-expanded',String(next))};
function route(){view=location.hash.slice(1);nav.dataset.open='false';$('menu').setAttribute('aria-expanded','false');msg('');render()}
addEventListener('hashchange',route);addEventListener('keydown',e=>{if(e.key==='F1'){e.preventDefault();location.hash='ajuda'}});
let lastPoll=0;
setInterval(async()=>{
 const a=active(),now=Date.now();if(!connected||!pollMs||busy||polling||!a||ended(a.status)||now-lastPoll<pollMs)return;
 polling=true;lastPoll=now;
 try{const v=await request('/api/jobs/'+encodeURIComponent(a.id));record(v);const p=$('job-panel');if(p&&activeID===a.id&&(a.status!==v.status||a.revision!==v.revision)){p.replaceChildren(el('h2','Estado do trabalho'));jobSummary(p)}}catch(e){msg('Consulta automática: '+e.message,true)}finally{polling=false}
},300);
status();route();
