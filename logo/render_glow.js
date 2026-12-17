const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:5600},deviceScaleFactor:2});
await p.goto('file://'+__dirname+'/variants2.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(1500);
await p.locator('#final2').screenshot({path:'png_final/royal_mebel_crown_sofa_glow_fon.png'});
await p.evaluate(()=>{document.getElementById('bgrect2').style.display='none'});
await p.locator('#final2').screenshot({path:'png_final/royal_mebel_crown_sofa_glow_transparent.png',omitBackground:true});
await b.close();})();
