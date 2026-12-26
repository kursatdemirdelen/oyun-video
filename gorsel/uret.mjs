// Görsel parçaları üretir: node uret.mjs <liste.json> <malzeme klasörü> <çıktı klasörü> [--olcek 1] [--kare 1.5,3] [ad ...]
// liste: [{ad, parca, sure, saydam, veri}]. Saydam parça .mov (ProRes 4444), diğerleri .mp4. --kare: video yerine o saniyelerin png'si.
import { bundle } from '@remotion/bundler';
import { openBrowser, renderMedia, renderStill, selectComposition } from '@remotion/renderer';
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const arg = process.argv.slice(2), al = ad => { const i = arg.indexOf(ad); return i < 0 ? null : arg.splice(i, 2)[1]; };
const olcek = +(al('--olcek') ?? 1), kareler = al('--kare')?.split(',').map(Number), [liste, malzeme, cikti, ...adlar] = arg;
const isler = JSON.parse(readFileSync(liste, 'utf8')).filter(i => !adlar.length || adlar.includes(i.ad)); mkdirSync(cikti, { recursive: true });
const tarayici = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(existsSync);
const ortak = { browserExecutable: tarayici, chromeMode: 'chrome-for-testing', chromiumOptions: { gl: 'angle' }, timeoutInMilliseconds: 120000 };
const serveUrl = await bundle({ enableCaching: false, entryPoint: path.join(path.dirname(fileURLToPath(import.meta.url)), 'src/index.js'), publicDir: path.resolve(malzeme) });
const puppeteerInstance = await openBrowser('chrome', ortak);
try {
  for (const i of isler) {
    const inputProps = { parca: i.parca, sure: i.sure, veri: i.veri }, composition = await selectComposition({ ...ortak, puppeteerInstance, serveUrl, id: 'Parca', inputProps }), b = Date.now();
    const cik = uz => path.join(path.resolve(cikti), i.ad + uz);
    if (kareler) for (const k of kareler) await renderStill({ ...ortak, puppeteerInstance, composition, serveUrl, inputProps, frame: Math.min(composition.durationInFrames - 1, Math.round(k * 60)), output: cik(`_${k}.png`), scale: olcek });
    else { let son = -1; await renderMedia({ ...ortak, puppeteerInstance, composition, serveUrl, inputProps, scale: olcek, concurrency: 3, muted: true, ...(i.saydam ? { codec: 'prores', proResProfile: '4444', imageFormat: 'png', pixelFormat: 'yuva444p10le', outputLocation: cik('.mov') } : { codec: 'h264', crf: 14, imageFormat: 'jpeg', jpegQuality: 95, outputLocation: cik('.mp4') }), onProgress: ({ progress }) => { const y = Math.floor(progress * 10) * 10; if (y > son) { son = y; console.log(`${i.ad} %${y}`); } } }); }
    console.log(`${i.ad} bitti ${((Date.now() - b) / 1000).toFixed(0)} sn`);
  }
} finally { await puppeteerInstance.close({ silent: true }); }
