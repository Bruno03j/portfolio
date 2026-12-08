// Grava carrossel.pdf (documento do LinkedIn) e png/pagina-NN.png a partir de carrossel.html.
// Uso: node render.js
const path = require('path'), fs = require('fs'), os = require('os');
const puppeteer = require('C:/Users/Usuário/Desktop/Outros/TN/08-Automacao-IA/monitor-sites/node_modules/puppeteer-core');

(async () => {
  const b = await puppeteer.launch({executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new',
    userDataDir: path.join(os.tmpdir(), 'carrossel-render')});
  const p = await b.newPage();
  await p.setViewport({width: 1080, height: 1350, deviceScaleFactor: 1});
  await p.goto('file:///' + path.join(__dirname, 'carrossel.html').replace(/\\/g, '/'), {waitUntil: 'networkidle0'});
  await p.evaluate(() => document.fonts.ready);
  // nada pode passar da página: confere cada seção
  const estouro = await p.evaluate(() => [...document.querySelectorAll('.pg')].map((pg, i) => {
    const c = pg.querySelector('.corpo');
    return c.scrollHeight > c.clientHeight + 1 ? `página ${i + 1}: corpo ${c.scrollHeight}px em ${c.clientHeight}px` : null;
  }).filter(Boolean));
  console.log(estouro.length ? 'ESTOURO: ' + estouro.join('; ') : 'nada estourado');
  await p.pdf({path: path.join(__dirname, 'carrossel.pdf'), width: '1080px', height: '1350px', printBackground: true});
  fs.mkdirSync(path.join(__dirname, 'png'), {recursive: true});
  const pgs = await p.$$('.pg');
  for (let i = 0; i < pgs.length; i++) {
    await pgs[i].screenshot({path: path.join(__dirname, 'png', `pagina-${String(i + 1).padStart(2, '0')}.png`)});
  }
  await b.close();
  console.log(`${pgs.length} páginas`);
})();
