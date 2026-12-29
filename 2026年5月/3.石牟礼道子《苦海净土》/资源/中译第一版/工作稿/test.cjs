const {chromium}=require('/Users/ttl/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const fs=require('fs'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('url');
(async()=>{
const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--mute-audio']});
try{
let p=await browser.newPage({viewport:{width:1300,height:850}});
p.on('pageerror',e=>console.error(e.message));p.setDefaultTimeout(5500);
await p.goto(pathToFileURL(path.resolve('../苦海净土·听校.html')).toString(),{waitUntil:'domcontentloaded'});
console.log('opened',await p.title(),await p.locator('article').count(),await p.locator('#hint').innerText());
await p.waitForFunction(()=>document.querySelector('audio').readyState>=1);
await p.evaluate(async()=>{audio.muted=true;await audio.play()});
await p.waitForTimeout(490);console.log('audio',await p.evaluate(()=>[audio.duration,audio.currentTime,audio.paused]));await p.evaluate(()=>audio.pause());
await p.locator('#p36').getByText('修改',{exact:true}).click();
await p.locator('textarea').fill('编辑验证\n第二行');await p.locator('#p36').getByText('收起').click();await p.locator('#p36').getByText('标为已核').click();
const [download]=await Promise.all([p.waitForEvent('download'),p.click('#backup')]);
const f=await download.path(),b=JSON.parse(fs.readFileSync(f,'utf8'));assert.equal(b.rows[35].current,'编辑验证\n第二行');assert(b.rows[35].checked);
await p.reload({waitUntil:'domcontentloaded'});assert.equal(await p.locator('#p36 .zh').textContent(),'编辑验证\n第二行');
await p.evaluate(()=>localStorage.clear());await p.reload({waitUntil:'domcontentloaded'});
p.on('dialog',async d=>{console.log(d.message());await d.accept()});
await p.click('#help');await p.setInputFiles('#load',{name:'test.json',mimeType:'application/json',buffer:fs.readFileSync(f)});
await p.waitForFunction(()=>document.querySelector('#p36 .zh').textContent.startsWith('编辑验证'));
let ids=[];for(let n=0;n<23;n++){await p.selectOption('#chapter',String(n));ids.push(...await p.evaluate(()=>Array.from(document.querySelectorAll('article'),n=>Number(n.id.slice(1)))));}
assert.deepEqual(ids,Array.from({length:1893},(_,i)=>i+32));console.log('all paragraphs',ids.length);
let failures=[];
for(let i=0;i<57;i++){
 await p.selectOption('#tracks',String(i));try{await p.waitForFunction(i=>audio.readyState>0&&Math.abs(audio.duration-tracks[i].duration)<1,i,{timeout:1400})}catch{failures.push(i+1)}
}
console.log('audio duration mismatches',failures);
await p.selectOption('#chapter','0');await p.setViewportSize({width:390,height:844});
console.log('mobile',await p.evaluate(()=>[document.documentElement.scrollWidth,document.querySelector('header').offsetHeight]));assert(!failures.length);
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
