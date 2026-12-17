const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:5600},deviceScaleFactor:2});
await p.goto('file://'+__dirname+'/variants.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(1500);
await p.locator('#avaRoom').screenshot({path:'png_final/royal_mebel_ROOM_AVA_glow.png'});
await b.close();})();
