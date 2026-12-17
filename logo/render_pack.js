const {chromium}=require('playwright');const fs=require('fs');const dir=__dirname+'/royal_mebel_logo_pack';
(async()=>{const b=await chromium.launch();
for(const f of fs.readdirSync(dir).filter(f=>f.endsWith('.svg'))){
 const svg=fs.readFileSync(dir+'/'+f,'utf8');const [,w,h]=svg.match(/width="(\d+)" height="(\d+)"/);
 const scale=f.includes('avatar')?1:2;
 const p=await b.newPage({viewport:{width:+w,height:+h},deviceScaleFactor:scale});
 await p.setContent(`<html><body style="margin:0;background:transparent">${svg}</body></html>`);
 await p.locator('svg').screenshot({path:dir+'/'+f.replace('.svg','.png'),omitBackground:true});await p.close();}
await b.close();})();
