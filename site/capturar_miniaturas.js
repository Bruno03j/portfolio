// Fotografa o primeiro quadro de cada caso para as miniaturas da página inicial.
//   node capturar_miniaturas.js
// Precisa do puppeteer-core e do Chrome instalado. Se o puppeteer-core não estiver
// nesta pasta, aponte PUPPETEER_CORE para ele (caminho da pasta do pacote).
const puppeteer = require(process.env.PUPPETEER_CORE || 'puppeteer-core');
const path = require('path'), fs = require('fs'), os = require('os');

const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const CASOS = ['01-dre', '02-vendas-metas', '03-estoque', '04-compras', '05-release', '06-powerbi', '07-orcamento-pessoal'];
const SAIDA = path.join(__dirname, 'img');

(async () => {
  fs.mkdirSync(SAIDA, {recursive: true});
  const b = await puppeteer.launch({executablePath: CHROME, headless: 'new', userDataDir: path.join(os.tmpdir(), 'portfolio-miniaturas')});
  const p = await b.newPage();
  await p.setViewport({width: 1280, height: 800, deviceScaleFactor: 1});
  await p.emulateMediaFeatures([{name: 'prefers-color-scheme', value: 'light'}]);
  for (const c of CASOS) {
    const arq = path.join(__dirname, '..', 'casos', c, 'index.html');
    await p.goto('file:///' + arq.replace(/\\/g, '/').split(' ').join('%20'), {waitUntil: 'networkidle0'});
    await p.evaluate(() => document.fonts.ready);
    await new Promise(r => setTimeout(r, 300));
    const destino = path.join(SAIDA, `caso-${c.slice(0, 2)}.jpg`);
    await p.screenshot({path: destino, type: 'jpeg', quality: 80, clip: {x: 0, y: 0, width: 1280, height: 800}});
    console.log(destino, Math.round(fs.statSync(destino).size / 1024) + ' KB');
  }
  // capa da página inicial para a prévia de link (1200 x 627, proporção do LinkedIn); precisa do docs/ já montado
  const inicio = path.join(__dirname, '..', 'docs', 'index.html');
  if (fs.existsSync(inicio)) {
    await p.setViewport({width: 1200, height: 627, deviceScaleFactor: 1});
    await p.goto('file:///' + inicio.replace(/\\/g, '/').split(' ').join('%20'), {waitUntil: 'networkidle0'});
    await p.evaluate(() => document.fonts.ready);
    const capa = path.join(SAIDA, 'capa.jpg');
    await p.screenshot({path: capa, type: 'jpeg', quality: 85, clip: {x: 0, y: 0, width: 1200, height: 627}});
    console.log(capa, Math.round(fs.statSync(capa).size / 1024) + ' KB');
  }
  await b.close();
})().catch(e => { console.error('FALHOU', e.message); process.exit(1); });
