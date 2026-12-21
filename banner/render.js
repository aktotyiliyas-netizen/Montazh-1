const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1350}});
await p.goto('file://'+__dirname+'/banner.html');await p.waitForTimeout(400);await p.screenshot({path:__dirname+'/../out/banner_shymkent.png'});await b.close()})();
