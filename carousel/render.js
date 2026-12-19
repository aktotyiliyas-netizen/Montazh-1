// Қазақша Instagram карусель: «Шындық па, миф пе?» — 10 слайд, 1080×1350.
// Іске қосу: node carousel/render.js  → carousel/out/01.png ... 10.png
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const DIR = __dirname;
const FONTS = path.join(DIR, '..', 'fonts');
const OUT = path.join(DIR, 'out');
fs.mkdirSync(OUT, { recursive: true });
const img = (n) => 'file://' + path.join(DIR, 'img', n + '.jpg');

// ===== НАСТРОЙКИ / МӘТІНДЕР =====
const HANDLE = ''; // мысалы: '@clinic_name' — бос болса көрсетілмейді
const Q = [
  {
    q: 'Сүт тіске пайдалы',
    qImg: 'boy', aImg: 'milk', truth: true,
    lead: 'Бұл шындық, бірақ тек балалар үшін.',
    text: 'Тіс тіндеріндегі кальций мен басқа минералдардың деңгейі тіс қызыл иектің астында дамып жатқан кезде қалыптасады. Тіс шыққаннан кейін ол қан арқылы минерал алуды тоқтатады.',
  },
  {
    q: 'Кофеден тіс қараяды',
    qImg: 'coffee', aImg: 'beans', truth: true,
    lead: 'Иә, кофе тістің түсіне әсер етеді.',
    text: 'Күніне 3–4 кеседен артық эспрессо, латте немесе капучино ішсеңіз, кіреукенің түсі өзгереді: ол қараяды, сарғыш, кейде тіпті қара-қоңыр реңкке енеді.',
  },
  {
    q: 'Фторидтер тіске зиянды',
    qImg: 'fluor', aImg: 'brush', truth: false,
    lead: 'Бұл — өте кең тараған қате түсінік.',
    text: 'Керісінше, фторидтер тісті нығайтып, кіреукені бұзылудан және кариестен қорғайды.',
  },
  {
    q: 'Тіс жібі кариес қаупін азайтады',
    qImg: 'teeth', aImg: 'floss', truth: true,
    lead: 'Тіс арасындағы қақ — жасырын қауіп.',
    text: 'Ол контактілі кариестің дамуына ықпал етеді, ал мұндай кариес бірден екі тісті зақымдайды. Сондықтан тіс жібі — тамаша шешім! 💯',
  },
];
// =================================

const css = `
@font-face{font-family:M;src:url(file://${FONTS}/Montserrat.ttf);font-weight:100 900}
@font-face{font-family:MA;src:url(file://${FONTS}/MontserratAlternates-ExtraBold.ttf);font-weight:800}
@font-face{font-family:MA;src:url(file://${FONTS}/MontserratAlternates-SemiBold.ttf);font-weight:600}
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;overflow:hidden;font-family:M;color:#1f2a2e}
.s{position:relative;width:1080px;height:1350px;overflow:hidden;
  background:linear-gradient(180deg,#f6f7f7 0%,#eceeee 100%)}
.s.teal{background:linear-gradient(180deg,#e3f1ef 0%,#cfe6e2 100%)}
.photo{position:absolute;left:0;right:0;bottom:0;width:100%;object-fit:cover;
  -webkit-mask-image:linear-gradient(180deg,transparent 0,#000 22%)}
.top{position:absolute;left:84px;right:84px;top:96px}
.num{font:700 30px M;letter-spacing:2px;color:#5aa49a;text-transform:uppercase}
.h{font:800 82px/1.08 M;margin-top:26px;letter-spacing:-1px}
.pills{display:flex;align-items:center;gap:26px;margin-top:48px}
.pill{font:600 40px M;padding:20px 46px;border-radius:24px;background:#fff;
  border:2.5px solid #d6dbdb;box-shadow:0 10px 30px rgba(0,0,0,.06)}
.vs{font:500 34px M;color:#8a9496}
.hint{position:absolute;right:60px;bottom:56px;font:600 30px M;color:#fff;
  background:rgba(31,42,46,.82);padding:18px 32px;border-radius:40px}
.badge{display:inline-flex;align-items:center;gap:16px;font:800 44px M;letter-spacing:2px;
  padding:20px 40px;border-radius:24px;color:#fff}
.badge.t{background:#3fae8f}.badge.f{background:#e0525a}
.lead{font:700 50px/1.2 M;margin-top:44px}
.txt{font:500 37px/1.5 M;margin-top:28px;color:#3a4549}
.handle{position:absolute;left:84px;bottom:56px;font:600 28px M;color:#6d7779}
.dots{position:absolute;left:84px;top:56px;display:flex;gap:10px}
.dots i{width:42px;height:6px;border-radius:3px;background:#d3d8d8}
.dots i.on{background:#5aa49a}
.cover .h{font-size:104px}
.cover .sub{font:500 40px/1.4 M;margin-top:30px;color:#3a4549}
.cta .h{font-size:78px}
.list{margin-top:46px;display:flex;flex-direction:column;gap:22px}
.row{display:flex;align-items:center;gap:26px;background:#fff;border-radius:26px;padding:26px 32px;
  box-shadow:0 10px 30px rgba(0,0,0,.05);font:600 36px M}
.row b{font:800 28px M;color:#fff;border-radius:16px;padding:10px 20px;min-width:190px;text-align:center}
.row b.t{background:#3fae8f}.row b.f{background:#e0525a}
.ask{margin-top:48px;font:700 44px/1.35 M}
.ask span{color:#5aa49a}
`;

const TOTAL = 2 + Q.length * 2;
const dots = (i) => `<div class="dots">${Array.from({ length: TOTAL }, (_, k) => `<i class="${k === i ? 'on' : ''}"></i>`).join('')}</div>`;
const handle = HANDLE ? `<div class="handle">${HANDLE}</div>` : '';
const pills = `<div class="pills"><div class="pill">шындық</div><div class="vs">vs</div><div class="pill">миф</div></div>`;

const slides = [];
slides.push(`<div class="s cover">${dots(0)}
  <img class="photo" src="${img('teeth')}" style="height:720px">
  <div class="top"><div class="num">Тіс туралы тест</div>
  <div class="h">Біліміңізді тексерейік!</div>
  <div class="sub">4 тұжырым — шындық па, әлде миф пе?</div>${pills}</div>
  <div class="hint">Парақтаңыз →</div></div>`);

Q.forEach((it, k) => {
  const i = 1 + k * 2;
  slides.push(`<div class="s">${dots(i)}
    <img class="photo" src="${img(it.qImg)}" style="height:${it.qImg === 'teeth' ? 640 : 700}px">
    <div class="top"><div class="num">Сұрақ ${k + 1} / ${Q.length}</div>
    <div class="h">${it.q}</div>${pills}</div>
    <div class="hint">Жауабы келесі слайдта →</div></div>`);
  slides.push(`<div class="s">${dots(i + 1)}
    <img class="photo" src="${img(it.aImg)}" style="height:${it.text.length > 150 ? 470 : 560}px">
    <div class="top"><div class="badge ${it.truth ? 't' : 'f'}">${it.truth ? '✓ ШЫНДЫҚ' : '✕ МИФ'}</div>
    <div class="lead">${it.lead}</div><div class="txt">${it.text}</div></div>${handle}</div>`);
});

slides.push(`<div class="s cta teal">${dots(TOTAL - 1)}
  <div class="top"><div class="num">Қорытынды</div>
  <div class="h">Дұрыс жауаптар</div>
  <div class="list">${Q.map((it) => `<div class="row"><b class="${it.truth ? 't' : 'f'}">${it.truth ? 'ШЫНДЫҚ' : 'МИФ'}</b>${it.q}</div>`).join('')}</div>
  <div class="ask">Нешеуін дұрыс таптыңыз?<br><span>Пікірде жазыңыз 👇</span></div>
  <div class="txt">Постты сақтап қойыңыз және достарыңызбен бөлісіңіз ✨</div></div>${handle}</div>`);

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1350 } });
  for (let i = 0; i < slides.length; i++) {
    const html = path.join(OUT, '_slide.html');
    fs.writeFileSync(html, `<!DOCTYPE html><html><head><meta charset="utf-8"><style>${css}</style></head><body>${slides[i]}</body></html>`);
    await page.goto('file://' + html, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
    const f = path.join(OUT, String(i + 1).padStart(2, '0') + '.png');
    await page.screenshot({ path: f });
    console.log(f);
  }
  fs.unlinkSync(path.join(OUT, '_slide.html'));
  await browser.close();
})();
