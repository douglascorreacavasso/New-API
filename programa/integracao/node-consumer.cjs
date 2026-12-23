'use strict';
// Author-owned fixed fixture consumer; no network, no arbitrary commands.
function convert(input){
 if(!input||typeof input!=='object'||Array.isArray(input)||Object.keys(input).sort().join(',')!=='mean,n,schema,unit,version'||input.schema!=='eco.summary.mm/1'||input.version!=='1.0.0')return {error:'schema_mismatch'};
 if(input.unit!=='mm')return {error:'unit_mismatch'};
 if(!Number.isFinite(input.mean)||!Number.isSafeInteger(input.n)||input.n<1||input.n>64||Math.abs(input.mean)>1e6)return {error:'invalid_value'};
 return {schema:'newapi.length.summary/1',version:'1.0.0',unit:'cm',mean_cm:input.mean/10,n:input.n};
}
module.exports={convert};
if(require.main===module){
 let input='';process.stdin.setEncoding('utf8');process.stdin.on('data',chunk=>{input+=chunk;if(input.length>8192){console.log(JSON.stringify({error:'size_limit'}));process.exit(2)}});
 process.stdin.on('end',()=>{try{const r=convert(JSON.parse(input));console.log(JSON.stringify(r));if(r.error)process.exitCode=2}catch(e){console.log(JSON.stringify({error:'invalid_json'}));process.exitCode=2}});
}