const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:7000},deviceScaleFactor:2});
await p.goto('file://'+__dirname+'/variants2.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(1500);
await p.locator('#ava').screenshot({path:'png_final/royal_mebel_INSTAGRAM_AVA_glow.png'});
await b.close();})();
