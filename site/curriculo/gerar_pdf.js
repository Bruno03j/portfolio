const path = require('path');
const puppeteer = require('c:/Users/Usuário/Desktop/Outros/TN/08-Automacao-IA/monitor-sites/node_modules/puppeteer-core');
(async () => {
  const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, userDataDir: path.join(process.env.TEMP, 'cv-chrome') });
  const p = await b.newPage();
  await p.goto('file:///' + path.join(__dirname, 'curriculo.html').split(path.sep).join('/'));
  await p.pdf({ path: path.join(__dirname, 'curriculo-bruno-joaquim.pdf'), format: 'A4', printBackground: true, preferCSSPageSize: true });
  await b.close();
})();
