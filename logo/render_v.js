const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:4400}});
await p.goto('file://'+__dirname+'/variants.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(1500);
for(const i of [1,2,3,4]) await p.locator('#v'+i).screenshot({path:`royal_variant_${i}.png`});
await b.close();})();
