const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:4400},deviceScaleFactor:2});
await p.goto('file://'+__dirname+'/variants.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(1500);
const names={3:'royal_mebel_gold_room',4:'royal_mebel_emblem'};
for(const i of [3,4]){
 await p.locator('#v'+i).screenshot({path:`png_final/${names[i]}_fon.png`});
 await p.evaluate(i=>{document.querySelector('#v'+i+' > rect:not(.sofa)').style.display='none';document.body.style.background='transparent'},i);
 await p.locator('#v'+i).screenshot({path:`png_final/${names[i]}_transparent.png`,omitBackground:true});
}
await b.close();})();
