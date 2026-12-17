const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:4400}});
await p.goto('file://'+__dirname+'/variants2.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(1500);
for(const i of [5,6,7,8]) await p.locator('#w'+i).screenshot({path:`royal_variant_${i}.png`});
await b.close();})();
