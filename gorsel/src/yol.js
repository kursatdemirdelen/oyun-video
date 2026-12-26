// Yol levhası, yol göstergesi, derinlikli fotoğraf, kaza canlandırma.
import * as T from 'three';
import { FONT, H, SARI, W, cikis, doku, ekranKamerasi, isik, karis, kutu, mat, oran, patla, resim, tir, tuval, yaz, yumusak } from './ortak.js';

export function levhaMesh(w, h, zemin, ciz) {
  const px = 300, yuz = doku(tuval(w * px, h * px, (c, a, b) => {
    c.fillStyle = zemin; c.fillRect(0, 0, a, b); for (let i = 0; i < 2600; i++) { c.fillStyle = `rgba(255,255,255,${.012 + .02 * ((i * 37 % 100) / 100)})`; c.fillRect((i * 7919) % a, (i * 104729) % b, 9, 9); }
    c.strokeStyle = '#fff'; c.lineWidth = 16; c.beginPath(); c.roundRect(24, 24, a - 48, b - 48, 48); c.stroke(); ciz(c, a, b);
  }));
  const gri = mat(0x9aa1a8, .4, .75), g = new T.Group(); kutu(g, [w, h, .1], [0, 0, 0], [gri, gri, gri, gri, new T.MeshStandardMaterial({ map: yuz, roughness: .85 }), gri]);
  return g;
}
/** props: yer, km, baslik */
export async function levha(p, { sure }) {
  const s = new T.Scene(); isik(s, { gunes: 2.5, ortam: 1.6, yon: [-4, 7, 9], alan: 12 }); const kam = ekranKamerasi(), g = new T.Group(), gri = mat(0x9aa1a8, .35, .8);
  const l = levhaMesh(8.2, 3.5, '#0b6b3c', (c, w, h) => {
    c.fillStyle = '#fff'; c.font = `330px ${FONT}`; c.textAlign = 'left'; c.fillText(p.yer, 120, 440); c.textAlign = 'right'; c.fillText(p.km, w - 120, 440);
    c.fillStyle = 'rgba(255,255,255,.9)'; c.fillRect(120, 520, w - 240, 10); c.textAlign = 'left'; let b = 330; do { b -= 10; c.font = `${b}px ${FONT}`; } while (c.measureText(p.baslik).width > w - 240); c.fillStyle = SARI; c.fillText(p.baslik, 120, 880);
  });
  l.position.y = -3.4; g.add(l); for (const x of [-3.2, 3.2]) { const d = new T.Mesh(new T.CylinderGeometry(.06, .06, 4, 14), gri); d.position.set(x, .3, 0); g.add(d); kutu(g, [.34, .3, .2], [x, -1.72, 0], gri, .04); }
  s.add(g);
  return { s, kam, bulanik: 5, kare(t) {
    const i = t - .1, d = i > 0 ? Math.exp(-i * 2.6) : 1; g.position.set(W / 200, H / 100 + .15 + (i > 0 ? 4.6 * d * Math.cos(i * 8) : 4.6) + 6 * Math.pow(oran(t, sure - .5, sure), 2), 0);
    g.rotation.set(.55 * d * Math.sin(i * 7), -.1 + .4 * d * Math.sin(i * 4.4) + .02 * Math.sin(t * 1.3), .03 * d * Math.sin(i * 5));
  } };
}
/** props: yer, km [ilk, son], hasar [ilk, son], hasarAni (sn) */
export async function gosterge(p, { sure }) {
  const [h0, h1] = p.hasar, an = p.hasarAni ?? 1.6;
  return { ust(c, t) {
    const g = cikis(t, 0, .45), c2 = yumusak(t, sure - .35, sure), v = h1 > h0 && t > an ? Math.exp(-(t - an) * 5) : 0; c.save();
    c.translate(-520 * (1 - g) - 520 * c2 + 16 * v * Math.sin(t * 95), 10 * v * Math.cos(t * 80));
    yaz(c, p.yer, 60, 112, 62, '#fff'); yaz(c, `${Math.round(karis(p.km[0], p.km[1], yumusak(t, .4, sure - .8)))} KM`, 60, 236, 124, SARI);
    const h = Math.round(karis(h0, h1, oran(t, an, an + .45))), kirmizi = h1 > h0 && t > an; c.translate(60, 314); c.scale(1 + .45 * v, 1 + .45 * v); yaz(c, `HASAR %${h}`, 0, 0, 66, kirmizi ? '#ff4334' : '#fff'); c.restore();
  } };
}
/** props: on (saydam png), arka, satirlar [..], yazi {x, y, boy} (ekran oranı) */
export async function foto(p, { sure }) {
  const s = new T.Scene(), kam = ekranKamerasi(), D = kam.position.z, duz = async (ad, z, ek = 1) => {
    const o = (D - z) / D * ek, m = new T.Mesh(new T.PlaneGeometry(W / 100 * o, H / 100 * o), new T.MeshBasicMaterial({ map: doku(await resim(ad)), transparent: true, toneMapped: false })); m.position.set(W / 200, H / 200, z); s.add(m); return m;
  };
  await duz(p.arka, -9, 1.12); const on = await duz(p.on, 0, 1.03); on.renderOrder = 3;
  const yaziT = tuval(2000, 1000, c => { p.satirlar.forEach((m, i) => { c.font = `430px ${FONT}`; const b = Math.min(1, 1960 / c.measureText(m).width); c.save(); c.translate(1000, 455 + i * 470); c.scale(b, 1); c.textAlign = 'center'; c.fillStyle = SARI; c.fillText(m, 0, 0); c.restore(); }); });
  const z = -4, o = (D - z) / D, y = new T.Mesh(new T.PlaneGeometry(p.yazi.boy * W / 100 * o, p.yazi.boy * W / 200 * o), new T.MeshBasicMaterial({ map: doku(yaziT), transparent: true, toneMapped: false })); s.add(y);
  const yx = W / 200 + (p.yazi.x - .5) * W / 100 * o, yy = H / 200 + (.5 - p.yazi.y) * H / 100 * o;
  return { s, kam, bulanik: 5, kare(t) { const f = t / sure - .5; kam.position.set(W / 200 + f * 1.5, H / 200 + f * .16, D - .25 - f * .5); kam.lookAt(W / 200 + f * .5, H / 200, -4); y.position.set(yx + 9 * (1 - cikis(t, .35, .8)), yy, z); } };
}

// Sola keskin viraj: s<0 düz giriş, 0..pi*R yay, sonrası düz çıkış. r: viraj merkezine uzaklık (şerit).
const R0 = 17, yolda = (u, r) => u < 0 ? [r, -u] : u < Math.PI * R0 ? [r * Math.cos(u / R0), -r * Math.sin(u / R0)] : [-r, u - Math.PI * R0];
/** props: ben, o (etiketler), soru, benRenk, oRenk */
export async function kaza(p) {
  const s = new T.Scene(); s.background = new T.Color(0x9fb4c4); s.fog = new T.Fog(0x9fb4c4, 70, 170); isik(s, { gunes: 3.1, ortam: 1.25, yon: [-22, 34, 16], alan: 48 });
  const cim = doku(tuval(1024, 1024, c => { c.fillStyle = '#53703f'; c.fillRect(0, 0, 1024, 1024); for (let i = 0; i < 26000; i++) { c.fillStyle = i % 3 ? 'rgba(30,50,20,.16)' : 'rgba(160,180,100,.13)'; c.fillRect((i * 7919) % 1024, (i * 104723) % 1024, 3 + i % 5, 3 + i % 4); } })); cim.wrapS = cim.wrapT = T.RepeatWrapping; cim.repeat.set(14, 14);
  const z = new T.Mesh(new T.PlaneGeometry(360, 360).rotateX(-Math.PI / 2), new T.MeshStandardMaterial({ map: cim, roughness: 1 })); z.receiveShadow = true; s.add(z);
  const serit = (r1, r2, renk, y, a = -70, b = Math.PI * R0 + 70, ek = {}) => {
    const n = Math.max(2, Math.ceil((b - a) / .8)), ps = [], ix = []; for (let i = 0; i <= n; i++) { const u = karis(a, b, i / n); for (const r of [r1, r2]) { const [x, q] = yolda(u, r); ps.push(x, y, q); } if (i < n) { const k = i * 2; ix.push(k, k + 1, k + 2, k + 1, k + 3, k + 2); } }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(ps, 3)); g.setIndex(ix); g.computeVertexNormals(); const m = new T.Mesh(g, mat(renk, .95, 0, { side: T.DoubleSide, ...ek })); m.receiveShadow = true; s.add(m); return m;
  };
  serit(10.4, 23.6, 0x6d6a5f, .015); serit(11, 23, 0x3b3f45, .03); serit(11.25, 11.45, 0xf2f2f2, .045); serit(22.55, 22.75, 0xf2f2f2, .045); for (let u = -70; u < Math.PI * R0 + 70; u += 5) serit(16.92, 17.08, 0xf2f2f2, .045, u, u + 2.6);
  const cizgi = serit(16.86, 17.14, 0xe3121c, .05, 26, 60, { emissive: 0xe3121c, emissiveIntensity: .9 });
  const krom = mat(0xb9c0c6, .35, .8); for (let u = -68; u < Math.PI * R0 + 68; u += 4) { const [x, q] = yolda(u, 24.2); kutu(s, [.16, .9, .16], [x, .45, q], krom); } { const pts = []; for (let u = -68; u <= Math.PI * R0 + 68; u += 1.5) { const [x, q] = yolda(u, 24.1); pts.push(new T.Vector3(x, .75, q)); } const b = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(pts), 400, .13, 8), krom); b.castShadow = true; s.add(b); }
  const govde = mat(0x5b4330, 1), yaprak = [mat(0x24452a, 1), mat(0x2f5633, 1), mat(0x1d3a26, 1)]; let k = 1; const rs = () => (k = (k * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 300; i++) { const x = (rs() - .5) * 170, q = -78 + rs() * 150, d = q < 0 ? Math.hypot(x, q) : Math.abs(x), b = .8 + rs() * .9; if ((d > 8.5 && d < 28) || (d < 9 && q > -9 && rs() < .75)) continue; kutu(s, [.4 * b, 1.4 * b, .4 * b], [x, .7 * b, q], govde); for (let n = 0; n < 3; n++) { const c = new T.Mesh(new T.ConeGeometry((1.9 - n * .45) * b, 2.4 * b, 9), yaprak[i % 3]); c.position.set(x, (2 + n * 1.35) * b, q); c.castShadow = true; s.add(c); } }
  for (let i = 0; i < 34; i++) { const u = -30 + rs() * 110, [x, q] = yolda(u, 27 + rs() * 5), m = new T.Mesh(new T.DodecahedronGeometry(.8 + rs() * 1.7), mat(0x7d7a74, 1)); m.position.set(x, .4, q); m.rotation.set(rs() * 3, rs() * 3, 0); m.castShadow = true; s.add(m); }
  const desen = doku(tuval(270, 460, c => { c.fillStyle = '#d1206a'; c.beginPath(); c.moveTo(40, 460); c.bezierCurveTo(0, 260, 180, 220, 130, 60); c.bezierCurveTo(260, 160, 250, 330, 230, 460); c.fill(); c.fillStyle = '#ffc400'; c.fillRect(90, 24, 100, 60); }));
  const ben = tir({ kabin: p.benRenk ?? 0x0d0e11 }), o = tir({ kabin: p.oRenk ?? 0x1f4fd0, desen, dorseRenk: '#b9d0ee' }); s.add(ben.kok, o.kok);
  const koy = (a, u, r) => { const pim = yolda(u, r(u)), onu = yolda(u + 3.4, r(u + 3.4)), arka = yolda(u - 9, r(u - 9)); a.kok.position.set(pim[0], .03, pim[1]); a.ceker.rotation.y = Math.atan2(-(onu[1] - pim[1]), onu[0] - pim[0]); a.dorse.rotation.y = Math.atan2(-(pim[1] - arka[1]), pim[0] - arka[0]); };
  const et = (m, renk) => { const e = new T.Sprite(new T.SpriteMaterial({ map: doku(tuval(1100, 300, (c, w, h) => yaz(c, m, w / 2, h - 70, 200, renk, 'center'))), depthTest: false, transparent: true })); e.renderOrder = 9; s.add(e); return e; };
  const e1 = et(p.ben, SARI), e2 = et(p.o, '#fff'), kam = new T.PerspectiveCamera(36, W / H, .1, 400), DEG = 3.5;  // DEG: değme anı (sn)
  const rB = u => 13.7 + 1.5 * yumusak(u, 14, 40), rO = u => 19.4 - 1.6 * yumusak(u, 14, 38), carp = new T.Mesh(new T.RingGeometry(.86, 1, 48).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ color: 0xffd23c, transparent: true, depthTest: false })); carp.renderOrder = 8; s.add(carp);
  return { s, kam, bulanik: 5, kare(t) {
    const x = t < DEG ? t / DEG : 1 + .035 * (1 - Math.exp(-(t - DEG) * 1.6)), uB = karis(-30, 45.5, x), uO = karis(-6, 34.5, x); koy(ben, uB, rB); koy(o, uO, rO);
    if (t > DEG) { const v = Math.exp(-(t - DEG) * 5) * Math.sin((t - DEG) * 34) * .05; o.kok.rotation.z = v; ben.kok.rotation.z = -v; } else o.kok.rotation.z = ben.kok.rotation.z = 0;
    const m = yolda(uO + 3.4, 16.9), n = (t - DEG) % .9; carp.position.set(m[0], 4.6, m[1]); carp.visible = t > DEG; carp.scale.setScalar(1.5 + n * 6); carp.material.opacity = Math.max(0, 1 - n / .8); cizgi.visible = t > DEG + .5 && (t * 2.4 % 1) < .7;
    const d = yumusak(t, DEG - 1.1, DEG + 1.1), a = yolda(karis(uB, uO, .5) - 4, 15), hx = karis(a[0], -5, d), hz = karis(a[1], -11, d); kam.position.set(hx + karis(17, 0, d), karis(15, 58, d), hz + karis(22, 14, d)); kam.lookAt(hx, 0, hz);
    for (const [e, A] of [[e1, ben], [e2, o]]) { const q = A.kok.position, b = kam.position.distanceTo(q) * .062, y = A.dorse.rotation.y; e.position.set(q.x - 6 * Math.cos(y), 5.2, q.z + 6 * Math.sin(y)); e.scale.set(b * 3.667, b, 1); }
  }, ust(c, t) { yaz(c, 'KAZA İNCELEMESİ', 60, 118, 76, '#fff'); if (t > DEG && t < DEG + .09) { c.fillStyle = 'rgba(255,255,255,.8)'; c.fillRect(0, 0, W, H); } patla(c, p.soru, W / 2, H - 70, 190, SARI, t, DEG + 1); } };
}
