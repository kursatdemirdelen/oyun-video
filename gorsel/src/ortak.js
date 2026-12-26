// Bütün parçaların ortak araçları: zaman eğrileri, yazı, doku, ışık, tır.
import * as T from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { staticFile } from 'remotion';

export const W = 1920, H = 1080, FONT = 'OyunVideoBaslik', SARI = '#ffd23c';
export const sinir = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const oran = (t, a, b) => sinir((t - a) / (b - a));
export const yumusak = (t, a, b) => { const x = oran(t, a, b); return x * x * (3 - 2 * x); };
export const cikis = (t, a, b) => 1 - Math.pow(1 - oran(t, a, b), 3);
export const karis = (a, b, u) => a + (b - a) * u;
/** Yazı/kart girişi: 0 -> hafif taşma -> 1 */
export const zipla = (t, a, s = .28) => { const x = oran(t, a, a + s); return x === 0 ? 0 : 1 + 2.2 * Math.pow(x - 1, 3) + 1.2 * Math.pow(x - 1, 2); };

export const tuval = (w, h, ciz) => { const c = document.createElement('canvas'); c.width = w; c.height = h; ciz(c.getContext('2d'), w, h); return c; };
export const doku = c => { const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 16; return t; };
export const resim = async ad => { const i = new Image(); i.src = staticFile(ad); await i.decode(); return i; };

export function yaz(c, metin, x, y, boy, renk = '#fff', hiza = 'left', kenar = '#000') {
  c.font = `${boy}px ${FONT}`; c.textAlign = hiza; c.textBaseline = 'alphabetic'; c.lineJoin = 'round';
  c.lineWidth = boy * .16; c.strokeStyle = kenar; c.strokeText(metin, x, y); c.fillStyle = renk; c.fillText(metin, x, y);
}
/** Ortasından büyüyerek gelen iri yazı */
export function patla(c, metin, x, y, boy, renk, t, bas, son = 1e9, aci = 0) {
  if (t < bas || t > son) return;
  c.save(); c.translate(x, y - boy * .4); c.rotate(aci); const o = zipla(t, bas) * (1 - .15 * yumusak(t, son - .15, son)); c.scale(o, o);
  c.font = `${boy}px ${FONT}`; const g = c.measureText(metin).width, s = Math.min(1, (W - 120) / g); c.scale(s, s);
  yaz(c, metin, 0, boy * .4, boy, renk, 'center'); c.restore();
}

export const mat = (renk, r = .55, m = 0, ek = {}) => new T.MeshStandardMaterial({ color: renk, roughness: r, metalness: m, ...ek });
export function kutu(ust, [w, h, d], [x, y, z], m, yuvarlak = 0) {
  const g = yuvarlak ? new RoundedBoxGeometry(w, h, d, 4, yuvarlak) : new T.BoxGeometry(w, h, d);
  const o = new T.Mesh(g, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; ust.add(o); return o;
}
export function isik(s, { gunes = 2.6, ortam = 1.3, yon = [8, 14, 10], alan = 30, renk = 0xfff1dc } = {}) {
  s.add(new T.HemisphereLight(0xdce8ff, 0x4a4438, ortam));
  const g = new T.DirectionalLight(renk, gunes); g.position.set(...yon); g.castShadow = true; g.shadow.mapSize.set(4096, 4096);
  Object.assign(g.shadow.camera, { left: -alan, right: alan, top: alan, bottom: -alan, near: .1, far: 160 }); g.shadow.bias = -.0004; g.shadow.normalBias = .02;
  s.add(g, g.target); return g;
}
/** Dünya birimi = piksel/100 olan kamera: z=0 düzlemi ekranla birebir, sol alt köşe (0,0) */
export function ekranKamerasi(fov = 35) {
  const k = new T.PerspectiveCamera(fov, W / H, .1, 400); k.position.set(W / 200, H / 200, H / 200 / Math.tan(fov * Math.PI / 360)); return k;
}
export const seritDoku = (n = 14) => doku(tuval(n * 100, 80, (c, w, h) => {
  for (let i = -1; i < n; i++) { c.fillStyle = i % 2 ? '#f4f4f4' : '#cf1420'; c.beginPath(); c.moveTo(i * 100, h); c.lineTo(i * 100 + 40, 0); c.lineTo(i * 100 + 141, 0); c.lineTo(i * 100 + 101, h); c.fill(); }
}));

/** Çekici + canlı hayvan dorsesi. Önü +x, orijin beşinci teker (kral pimi). `dorse` ayrı döner. */
export function tir({ kabin = 0x101216, desen = null, dorseRenk = '#eceeef' } = {}) {
  const kok = new T.Group(), ceker = new T.Group(), dorse = new T.Group(); kok.add(ceker, dorse);
  const boya = mat(kabin, .22, .45), siyah = mat(0x17181b, .8), cam = mat(0x33434f, .06, .85), krom = mat(0xc9ced4, .2, .95);
  const teker = (ust, x, z) => {
    const l = new T.Mesh(new T.CylinderGeometry(.52, .52, .36, 28).rotateX(Math.PI / 2), mat(0x141416, .95)); l.position.set(x, .52, z); l.castShadow = true; ust.add(l);
    const j = new T.Mesh(new T.CylinderGeometry(.29, .29, .38, 18).rotateX(Math.PI / 2), krom); j.position.copy(l.position); ust.add(j);
  };
  const yan = doku(tuval(2600, 680, (c, w, h) => {
    c.fillStyle = dorseRenk; c.fillRect(0, 0, w, h); c.fillStyle = 'rgba(0,0,0,.13)'; for (let i = 0; i <= 13; i++) c.fillRect(i * 200 - 3, 0, 6, h); for (const y of [212, 424]) c.fillRect(0, y, w, 6);
    c.fillStyle = '#3c4147'; for (let r = 0; r < 3; r++) for (let i = 0; i < 13; i++) for (let k = 0; k < 5; k++) c.fillRect(i * 200 + 28, 46 + r * 212 + k * 24, 144, 12);
    c.fillStyle = 'rgba(0,0,0,.25)'; c.fillRect(0, h - 14, w, 14);
  }));
  const yuz = new T.MeshStandardMaterial({ map: yan, roughness: .5 }), duz = mat(dorseRenk, .5);
  const govde = new T.Mesh(new T.BoxGeometry(13, 3.4, 2.5), [duz, duz, duz, duz, yuz, yuz]); govde.position.set(-5.3, 2.8, 0); govde.castShadow = govde.receiveShadow = true; dorse.add(govde);
  kutu(dorse, [12.6, .3, 1.6], [-5.3, .95, 0], siyah); for (const z of [-1, 1]) for (const x of [-7.7, -9, -10.3]) teker(dorse, x, z);
  for (const z of [-.95, .95]) kutu(dorse, [.06, .2, .4], [-11.82, 1.25, z], mat(0xff2a20, .4, 0, { emissive: 0xff1a10, emissiveIntensity: 1.4 }));
  kutu(ceker, [5.6, .35, 1.1], [1.6, .85, 0], siyah); kutu(ceker, [2.25, 2.95, 2.5], [3.3, 2.35, 0], boya, .16); kutu(ceker, [1.9, .75, 2.3], [3.05, 4.05, 0], boya, .22);
  kutu(ceker, [.12, 1.05, 2.2], [4.4, 3.0, 0], cam, .04); for (const z of [-1.255, 1.255]) { kutu(ceker, [1.0, .85, .03], [3.75, 3.0, z], cam); kutu(ceker, [.16, .85, .22], [4.35, 2.95, z * 1.14], siyah, .04); }
  kutu(ceker, [.1, 1.0, 1.7], [4.42, 1.65, 0], siyah, .03); for (const y of [1.35, 1.65, 1.95]) kutu(ceker, [.12, .05, 1.6], [4.44, y, 0], krom);
  kutu(ceker, [.35, .5, 2.52], [4.32, .8, 0], boya, .08); for (const z of [-.98, .98]) kutu(ceker, [.1, .2, .42], [4.47, 1.12, z], mat(0xffffff, .3, 0, { emissive: 0xfff0c8, emissiveIntensity: 2.2 }));
  for (const z of [-1.1, 1.1]) { const d = new T.Mesh(new T.CylinderGeometry(.36, .36, 1.5, 20).rotateZ(Math.PI / 2), krom); d.position.set(1.4, .95, z * .95); d.castShadow = true; ceker.add(d); }
  if (desen) for (const z of [-1.262, 1.262]) { const p = new T.Mesh(new T.PlaneGeometry(1.35, 2.3), new T.MeshStandardMaterial({ map: desen, transparent: true, roughness: .4 })); p.position.set(2.88, 2.35, z); if (z < 0) p.rotation.y = Math.PI; ceker.add(p); }
  for (const z of [-1.05, 1.05]) { teker(ceker, 3.45, z); teker(ceker, 0, z); }
  return { kok, ceker, dorse };
}

/** Donuk bakışlı sığır. Önü +z. `kafa`, `kapak` (göz kapakları) dışarıdan oynatılır. */
export function sigir() {
  const kok = new T.Group(), beyaz = mat(0xf3efe6, .85), kara = mat(0x1b1817, .85), pembe = mat(0xe59a97, .7), boynuz = mat(0xd9c9a3, .6);
  kutu(kok, [1.5, 1.45, 2.6], [0, 1.8, -1.1], beyaz, .34); kutu(kok, [1.54, .85, .95], [0, 2.05, -1.6], kara, .3); kutu(kok, [1.53, .6, .5], [.02, 1.55, -.45], kara, .22);
  for (const x of [-.48, .48]) for (const z of [-2, -.2]) { kutu(kok, [.38, 1.2, .38], [x, .62, z], beyaz, .1); kutu(kok, [.42, .24, .42], [x, .12, z], kara, .06); }
  const kafa = new T.Group(); kafa.position.set(0, 2.85, .5); kok.add(kafa);
  kutu(kafa, [1.12, 1.2, 1.02], [0, 0, 0], beyaz, .26); kutu(kafa, [.5, .8, .2], [-.31, .16, .44], kara, .09); kutu(kafa, [.92, .56, .5], [0, -.42, .52], pembe, .2);
  for (const x of [-.2, .2]) kutu(kafa, [.13, .17, .06], [x, -.38, .76], kara, .03); kutu(kafa, [.42, .05, .05], [0, -.6, .75], mat(0x9c5553, .8), .02);
  const kapak = [];
  for (const y of [-1, 1]) {
    const g = new T.Mesh(new T.SphereGeometry(.165, 24, 18), mat(0xffffff, .25)); g.position.set(y * .3, .16, .5); g.scale.z = .5; kafa.add(g);
    const b = new T.Mesh(new T.SphereGeometry(.09, 20, 14), mat(0x0a0a0a, .1)); b.position.set(y * .285, .13, .565); b.scale.z = .5; kafa.add(b);
    const k = kutu(kafa, [.38, .17, .1], [y * .3, .27, .56], y < 0 ? kara : beyaz, .04); kapak.push(k);
    const kl = kutu(kafa, [.55, .26, .12], [y * .8, .3, -.05], y < 0 ? kara : beyaz, .06); kl.rotation.z = -y * .28;
    const h = new T.Mesh(new T.ConeGeometry(.11, .46, 16), boynuz); h.position.set(y * .4, .76, 0); h.rotation.z = -y * .35; h.castShadow = true; kafa.add(h);
  }
  const kupe = kutu(kafa, [.2, .24, .04], [.98, .16, .04], mat(0xffc400, .5), .02); kupe.rotation.z = -.2;
  return { kok, kafa, kapak };
}
