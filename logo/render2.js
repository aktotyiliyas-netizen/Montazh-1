const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1600,height:2100}});
await p.goto('file://'+__dirname+'/logo2.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(1500);
await p.locator('#horiz').screenshot({path:'royal_mebel_v2_horizontal.png'});
await p.locator('#profile').screenshot({path:'royal_mebel_v2_profile.png'});
await b.close();})();
