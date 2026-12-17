const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:3100}});
await p.goto('file://'+__dirname+'/logo4.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(1500);
await p.locator('#profile').screenshot({path:'royal_mebel_v4_profile.png'});
await p.locator('#story').screenshot({path:'royal_mebel_v4_story.png'});
await b.close();})();
