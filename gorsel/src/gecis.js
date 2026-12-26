// Sahne geçişleri. A ve B gerçek klip; `stil(t, sure)` klip katmanlarını, `kare(t)` üstteki 3B'yi oynatır.
import * as T from 'three';
import { H, W, doku, ekranKamerasi, isik, karis, kutu, mat, oran, seritDoku, tir, tuval, yumusak } from './ortak.js';

const tirGecis = {
  stil: (t, S) => ({ a: { display: t < S * .5 ? 'block' : 'none' }, b: { display: t >= S * .5 ? 'block' : 'none' } }),
  async kur(p, { sure }) {
    const s = new T.Scene(), kam = ekranKamerasi(), o = tir({ kabin: p.kabin }); isik(s, { gunes: 2.6, ortam: 1.5, yon: [6, 12, 22], alan: 40 }); o.kok.scale.setScalar(3.35); o.kok.position.set(0, -4.6, -.5); s.add(o.kok);
    return { s, kam, bulanik: 12, kare(t) { const u = oran(t, 0, sure); o.kok.position.x = karis(-20, 64, u); kam.position.y = H / 200 + .07 * Math.sin(t * 75) * yumusak(u, .2, .4) * (1 - yumusak(u, .6, .85)); } };
  },
};
const tunel = {
  stil: (t, S) => { const a = oran(t, 0, S * .5), b = oran(t, S * .56, S); return { a: { display: t < S * .5 ? 'block' : 'none', transform: `scale(${1 + .9 * a * a})` }, b: { display: t >= S * .5 ? 'block' : 'none', transform: `scale(${1.35 - .35 * (1 - (1 - b) ** 2)})` } }; },
  async kur(p, { sure }) {
    const s = new T.Scene(), kam = new T.PerspectiveCamera(62, W / H, .05, 400), L = 90, R = 5;
    const kemer = r => { const k = new T.Shape(); k.moveTo(-r, -2.4); k.lineTo(r, -2.4); k.lineTo(r, 0); k.absarc(0, 0, r, 0, Math.PI); k.lineTo(-r, -2.4); return k; };
    const beton = doku(tuval(1024, 512, (c, w, h) => { c.fillStyle = '#57514a'; c.fillRect(0, 0, w, h); for (let i = 0; i < 260; i++) { c.fillStyle = `rgba(${i % 2 ? '0,0,0' : '255,240,210'},.05)`; c.fillRect((i * 7919) % w, (i * 104729) % h, 150, 34); } const g = c.createLinearGradient(0, 0, w, 0); g.addColorStop(0, 'rgba(0,0,0,.42)'); g.addColorStop(.5, 'rgba(255,205,120,.34)'); g.addColorStop(1, 'rgba(0,0,0,.42)'); c.fillStyle = g; c.fillRect(0, 0, w, h); }));
    beton.wrapS = beton.wrapT = T.RepeatWrapping; const nk = kemer(R).getPoints(40), ps = [], uv = [], ix = []; let yol = 0;
    nk.forEach((n, i) => { if (i) yol += n.distanceTo(nk[i - 1]); for (const q of [0, 1]) { ps.push(n.x, n.y, -q * L); uv.push((q * L - .5) / 5, yol / 9); } if (i) { const k = i * 2; ix.push(k - 2, k - 1, k, k - 1, k + 1, k); } });
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(ps, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2)); g.setIndex(ix); g.computeVertexNormals();
    const G = new T.Group(); s.add(G); G.add(new T.Mesh(g, new T.MeshBasicMaterial({ map: beton, side: T.DoubleSide })));
    const lamba = new T.MeshBasicMaterial({ color: 0xffdf9e }); for (let z = -3; z > -L; z -= 5) for (const x of [-1, 1]) kutu(G, [.35, .1, 2.6], [x * 2.6, 4.05, z], lamba).rotation.z = -x * .55;
    const asf = new T.Mesh(new T.PlaneGeometry(2 * R, L).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ color: 0x24252a })); asf.position.set(0, -2.38, -L / 2); G.add(asf); for (let z = -2; z > -L; z -= 6) kutu(G, [.16, .02, 3], [0, -2.35, z], new T.MeshBasicMaterial({ color: 0xe8e8e8 }));
    const dis = kemer(R + 1.1); dis.holes.push(new T.Path(kemer(R - .02).getPoints(40))); const agiz = new T.Mesh(new T.ExtrudeGeometry(dis, { depth: 1.2, bevelEnabled: false }), mat(0x8c867c, .95)); G.add(agiz); isik(s, { gunes: 1.6, ortam: 1.5, yon: [3, 8, 12] });
    const kor = new T.Mesh(new T.CircleGeometry(R * 1.3, 40), new T.MeshBasicMaterial({ color: 0x0a0a0c })); kor.position.z = -L + .1; G.add(kor);
    return { s, kam, bulanik: 12, kare(t) { const u = t / sure; kam.position.z = u < .34 ? karis(95, 4, Math.pow(u / .34, .55)) : karis(4, -L - 3, Math.pow((u - .34) / .66, 1.15)); kor.visible = u < .5; kam.position.y = .1; kam.rotation.z = .035 * Math.sin(u * Math.PI * 2); G.visible = u < .995; } };
  },
};
const BAR = t => { const u = t * t * (2.4 * t - 1.4); return -u * 96; };  // kol önce hafif çöker, sonra kalkar
const giseKolu = {
  stil: (t, S) => ({ a: { transformOrigin: '0% 100%', transform: `rotate(${BAR(oran(t, S * .2, S))}deg)`, boxShadow: '0 0 60px rgba(0,0,0,.6)' }, b: {} }),
  async kur(_, { sure }) {
    const s = new T.Scene(), kam = ekranKamerasi(), g = new T.Group(); isik(s, { gunes: 2.4, ortam: 1.7, yon: [6, 14, 16], alan: 24 });
    kutu(g, [23, .62, .3], [11, .1, .2], new T.MeshStandardMaterial({ map: seritDoku(16), roughness: .4 }), .06); kutu(g, [2.2, 1.1, .5], [-.9, .1, .1], mat(0x33373c, .5)); s.add(g); const d = kutu(s, [1.5, 5, 1.2], [.35, -2.2, .4], mat(0xf2b705, .4), .12);
    return { s, kam, bulanik: 12, kare(t) { const v = yumusak(t, 0, sure * .16); g.position.set(0, karis(-1, 0, v), 0); d.position.y = karis(-3.6, -2.2, v) - 3 * yumusak(t, sure * .8, sure); g.rotation.z = -BAR(oran(t, sure * .2, sure)) * Math.PI / 180; } };
  },
};
export const GECIS = { tir: tirGecis, tunel, gise: giseKolu };
