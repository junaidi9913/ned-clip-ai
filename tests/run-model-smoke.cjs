const { chromium } = require('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
  const page=await browser.newPage();
  page.on('console',m=>{if(m.type()==='error')process.stderr.write('[browser] '+m.text()+'\\n')});
  page.on('pageerror',e=>process.stderr.write('[pageerror] '+e.message+'\\n'));
  page.on('requestfailed',r=>process.stderr.write('[requestfailed] '+r.url()+' — '+r.failure()?.errorText+'\\n'));
  await page.goto('http://127.0.0.1:8765/tests/model-smoke.html',{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>window.__nedModels?.done===true,null,{timeout:1200000});
  const result=await page.evaluate(()=>window.__nedModels);
  process.stdout.write(JSON.stringify(result,null,2)+'\\n');
  if(!result.ok)throw new Error('One or more real model inference smoke tests failed.');
  await page.goto('http://127.0.0.1:8765/web/local-editor.html',{waitUntil:'domcontentloaded'});
  await page.locator('#video').setInputFiles('tests/fixtures/editor-e2e.mp4');
  await page.waitForFunction(()=>{const v=document.querySelector('#sourcePreview');return v&&v.readyState>=1&&Number.isFinite(v.duration)},null,{timeout:30000});
  await page.locator('#rights').check();
  await page.locator('#run').click();
  await page.waitForFunction(()=>{const s=document.querySelector('#status')?.textContent||'';return s.includes('Selesai!')||s.includes('Proses belum berhasil:')},null,{timeout:1200000});
  const appResult=await page.evaluate(()=>({status:document.querySelector('#status')?.textContent,visible:!document.querySelector('#resultCard')?.classList.contains('hidden'),width:document.querySelector('#resultPreview')?.videoWidth,height:document.querySelector('#resultPreview')?.videoHeight,duration:document.querySelector('#resultPreview')?.duration,download:document.querySelector('#download')?.href?.startsWith('blob:')}));
  process.stdout.write('EDITOR END-TO-END: '+JSON.stringify(appResult)+'\\n');
  if(!appResult.status?.includes('Selesai!')||!appResult.visible||appResult.width!==720||appResult.height!==1280||!appResult.download)throw new Error('Integrated local editor did not complete valid MP4 export.');
 }finally{await browser.close()}
})().catch(e=>{process.stderr.write((e.stack||e.message||String(e))+'\\n');process.exit(1)});
