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
 }finally{await browser.close()}
})().catch(e=>{process.stderr.write((e.stack||e.message||String(e))+'\\n');process.exit(1)});
