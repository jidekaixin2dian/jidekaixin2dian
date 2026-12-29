'use strict';
// Run with Playwright (Chromium) and ffmpeg. Pass the local portfolio checkout.
// node build/showcase.cjs ../jidekaixin2dian.github.io
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const site = process.argv[2];
if (!site) throw Error('Pass the portfolio repository path');
const directory = path.join(__dirname, '../assets/profile');
const data = (file, type) =>
  `data:${type};base64,${fs.readFileSync(path.join(site,file)).toString('base64')}`;
const img = file => data(`images/${file}`,file.endsWith('svg') ? 'image/svg+xml' : 'image/webp');
const type = ['dm-sans-latin','jk-text','jk-extra'].map((name,n) =>
  `@font-face{font-family:face${n};font-weight:400 800;src:url(${data(`fonts/${name}.woff2`,'font/woff2')})}`).join('');
const arrow = `<svg width="1em" height="1em" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 19 19 5M6 5h13v13"/></svg>`;
const style = `
  ${type}
  * { box-sizing:border-box; margin:0 }
  body { font:500 29px/1.3 face0,face1,face2,sans-serif; color:#16181c; letter-spacing:-.02em }
  main { width:100vw; height:100vh; border-radius:38px; overflow:hidden; position:relative; isolation:isolate }
  img { position:absolute; z-index:-1; pointer-events:none }
  h1 { font-size:75px; letter-spacing:-.05em; font-weight:700; line-height:1.18 }
  p { margin-top:16px }
  .hello { display:flex; justify-content:center; align-items:flex-start; flex-direction:column;
    padding:0 0 0 78px; background:radial-gradient(ellipse at 85% 90%,#e6edff,transparent 66%),#f5f6f8 }
  .hello img { width:57%; right:1%; transform:rotate(-5deg) }
  .hello p { color:#484c55 }
  .hello span { margin-top:40px; color:#0064cb; font-weight:610; display:flex; gap:9px; align-items:center; font-size:27px }
  .fps { background:#070b19 url(${img('trails.webp')}) center/cover; color:white;
    display:flex; flex-direction:column; justify-content:center; padding-left:78px }
  .fps p { color:#d6e7ff }
  .fps img { width:50%; right:3%; top:50%; transform:translateY(-50%) }
  .tile { text-align:center; padding-top:54px; border-radius:32px }
  .tile h1 { font-size:58px }
  .tile p { margin-top:10px; font-size:29px }
  .tile .out, .fps .out { color:white; background:#091225c2; border-radius:50%; display:grid; place-items:center;
    position:absolute; bottom:26px; right:26px; width:58px; height:58px }
  .fps .out { background:#ffffff2b }
  .recall { background:linear-gradient(154deg,#eff9ff 5%,#c7e2ff 45%,#84acfa 100%); color:#101d32 }
  .recall img { width:86%; left:7%; top:27%; filter:drop-shadow(0 20px 18px #24457855) }
  .recall i { display:block; position:absolute; z-index:-2; border-radius:50%; aspect-ratio:1; top:91%; left:53%;
    transform:translate(-50%,-50%); box-shadow:inset 0 2px 4px #ffffffcf,inset 0 -20px 54px #ffffff91,0 15px 48px #6f8dde38 }
  .walk { color:#351b31; background:#ffe9d1 }
  .walk img { inset:0; width:100% }
  @media (max-width:800px) {
    .hello { align-items:center; justify-content:flex-end; padding:0 0 50px }
    .hello img { width:82%; top:6%; right:9% }
    .hello h1 { font-size:65px }
    .hello p { font-size:30px }
    .hello span { margin-top:22px; font-size:30px }
    .fps { padding:0 0 0 38px; background-position:center }
    .fps h1 { font-size:54px }
    .fps p { font-size:28px; max-width:10em }
    .fps img { width:56%; right:0 }
    .tile.small h1 { font-size:68px }
    .tile.small p { display:none }
    .tile.small { padding-top:70px }
    .tile.small .out { width:68px; height:68px; font-size:38px }
    .fps .out { width:46px; height:46px; bottom:16px; right:16px; font-size:24px }
  }`;

async function build(page) {
  // WebCodecs requires a secure context. Serve a blank page entirely in memory.
  await page.route('https://portfolio.invalid/', route => route.fulfill({contentType:'text/html',body:'<!doctype html>'}));
  await page.goto('https://portfolio.invalid/');
  const card = async (file, width, height, cls, content) => {
    await page.setViewportSize({width,height});
    await page.setContent(`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>${style}</style><main class="${cls}">${content}</main></html>`);
    await page.evaluate(async()=>{
      await document.fonts.ready;
      await Promise.all(Array.from(document.images,i=>i.decode()));
    });
    const png = await page.screenshot({omitBackground:true});
    execFileSync('ffmpeg',['-v','error','-y','-i','pipe:0','-c:v','libwebp','-quality','94',
      '-compression_level','5',path.join(directory,`${file}.webp`)],{input:png});
  };

  const greeting = `<img src="${img('hello.webp')}"><h1>记得开心一点</h1><p>和 AI 一起做工具，也在上海散步。</p><span>个人作品集 ${arrow}</span>`;
  await card('hello',1240,430,'hello',greeting);
  await card('hello-small',780,590,'hello',greeting);

  // Pick the fully separated frame from the actual Blender animation.
  const open = await page.evaluate(async src=>{
    const data = await (await fetch(src)).arrayBuffer();
    const decoder = new ImageDecoder({type:'image/webp',data});
    const {image} = await decoder.decode({frameIndex:36});
    const canvas = document.createElement('canvas');
    canvas.width = image.displayWidth;
    canvas.height = image.displayHeight;
    canvas.getContext('2d').drawImage(image,0,0);
    image.close();
    decoder.close();
    return canvas.toDataURL();
  },img('velocity-motion.webp'));
  const link = `<span class="out">${arrow}</span>`;
  const fps = `<img src="${open}"><h1>FPS 帧律</h1><p>改了设置，<br>游戏更稳了吗？</p>${link}`;
  await card('velocity',1240,470,'fps',fps.replace('<br>',''));
  await card('velocity-small',780,370,'fps',fps);
  const echoes = [115,92,69,46].map(w=>`<i style="width:${w}%"></i>`).join('');
  const recall = `${echoes}<h1>Recall Search</h1><p>找回聊过的那句话。</p><img src="${img('lens-sculpture.webp')}">${link}`;
  const river = ['shanghai','river-gulls','river-glints','ferry'].map(n=>`<img src="${img(n+'.svg')}">`).join('');
  const walk = `${river}<h1>出去一下</h1><p>在上海，留半天去散步。</p>${link}`;
  for (const [name, content] of Object.entries({recall,walk})) {
    await card(name,610,610,'tile '+name,content);
    await card(name+'-small',610,610,'tile small '+name,content);
  }
}

(async()=>{
  const browser = await chromium.launch();
  try { await build(await browser.newPage({deviceScaleFactor:2})); }
  finally { await browser.close(); }
})();
