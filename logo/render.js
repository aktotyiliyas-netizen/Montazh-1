const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1080}});
await p.goto('file://'+__dirname+'/logo.html');await p.waitForTimeout(2500);await p.evaluate(()=>document.fonts.ready);
await p.locator('#logo').screenshot({path:'royal_mebel_logo.png'});
const svg=await p.locator('#logo').evaluate(e=>e.outerHTML);require('fs').writeFileSync('royal_mebel_logo.svg',svg);
await b.close();})();
