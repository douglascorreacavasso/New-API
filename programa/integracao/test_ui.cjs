'use strict';
const {chromium}=require(process.env.PW_MODULE);
const fs=require('fs');
(async()=>{
 const browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1440,height:900}});
 const checks={};const pageErrors=[];page.on('pageerror',e=>pageErrors.push(String(e)));
 try{
  await page.goto('http://127.0.0.1:8769/',{waitUntil:'networkidle'});
  await page.waitForFunction(()=>document.getElementById('connection').textContent.includes('Servidor local'));
  checks.live_banner=await page.locator('#static-state').textContent()==='Abstenção';
  checks.default_contract_visible=await page.locator('#view-contratos').isVisible();
  await page.screenshot({path:process.env.RUNNER_TEMP+'/integ-contract.png'});
  await page.locator('.tab[data-tab=provas]').click();await page.locator('#run').click();
  await page.waitForFunction(()=>document.getElementById('result').textContent.includes('Prova real concluída'));
  checks.normal_result_real=(await page.locator('#result').textContent()).includes('2.5 cm');
  await page.screenshot({path:process.env.RUNNER_TEMP+'/integ-prova.png'});
  await page.locator('.tab[data-tab=grafo]').click();
  checks.graph_all_passed=await page.locator('.node.done').count()===3;
  await page.locator('.tab[data-tab=recibos]').click();
  const r=JSON.parse(await page.locator('#receipt').textContent());checks.receipt_real=r.state==='fixture_passed'&&r.receipt_sha256.length===64&&r.promoted===false;
  checks.export_enabled=await page.locator('#export').isEnabled();
  await page.locator('.tab[data-tab=provas]').click();await page.locator('#scenario').selectOption('unit_mismatch');await page.locator('#run').click();
  await page.waitForFunction(()=>document.getElementById('result').textContent.includes('Abstenção: unit_mismatch'));
  checks.negative_real=(await page.locator('#result').textContent()).includes('preservado: sim');
  await page.locator('.tab[data-tab=grafo]').click();checks.cascade_visible=await page.locator('.node.blocked').count()===2;
  await page.screenshot({path:process.env.RUNNER_TEMP+'/integ-cascade.png'});
  await page.setViewportSize({width:390,height:844});await page.locator('.tab[data-tab=provas]').click();
  checks.mobile_no_overflow=await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1);
  checks.mobile_controls=await page.locator('#run').isVisible();
  await page.screenshot({path:process.env.RUNNER_TEMP+'/integ-mobile.png',fullPage:true});
  checks.no_js_errors=pageErrors.length===0;
  fs.writeFileSync(process.env.RUNNER_TEMP+'/integ-ui-proof.json',JSON.stringify({checks,passed:Object.values(checks).every(Boolean),pageErrors},null,2));
  console.log(JSON.stringify({checks,passed:Object.values(checks).every(Boolean),pageErrors}));
  if(!Object.values(checks).every(Boolean))process.exitCode=1;
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
