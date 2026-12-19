import puppeteer from 'puppeteer-core'; import fs from 'fs';
const tl=JSON.parse(fs.readFileSync(process.argv[2]));const times=process.argv[3].split(',').map(Number);
const b=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--allow-file-access-from-files']});
const p=await b.newPage();await p.setViewport({width:1080,height:1920});p.on('pageerror',e=>console.log('ERR',e.message));p.on('console',m=>{if(m.type()==='error')console.log('CON',m.text())});
await p.goto('file:///home/claude/social-autopilot/generator/story.html');await p.evaluate(d=>window.setData(d),tl);
fs.mkdirSync('/tmp/sts',{recursive:true});for(const [i,t] of times.entries()){const d=await p.evaluate(t=>{window.draw(t);return document.getElementById('c').toDataURL('image/jpeg',.85)},t);fs.writeFileSync(`/tmp/sts/s${String(i).padStart(3,'0')}.jpg`,Buffer.from(d.split(',')[1],'base64'))}
await b.close();
