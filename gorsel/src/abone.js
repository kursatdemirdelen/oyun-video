// Abone / beğeni şakaları. Metinler props'tan gelir; kanalın dili seans dosyasında durur.
import * as T from 'three';
import { FONT, H, SARI, W, cikis, isik, karis, kutu, mat, oran, patla, sigir, yaz, yumusak, zipla } from './ortak.js';
import { levhaMesh } from './yol.js';

/** Yaklaşan levhalar: son çıkış kaçar, navigasyon yeniden hesaplar. props: levhalar [[satır1, satır2, renk]], nav [satır1, satır2] */
export async function sonCikis(p) {
  const s = new T.Scene(); isik(s, { gunes: 2.4, ortam: 1.6, yon: [-5, 8, 20], alan: 30 }); const kam = new T.PerspectiveCamera(46, W / H, .1, 300), gri = mat(0x9aa1a8, .35, .8), A = 1.45;
  const L = p.levhalar.map(([a, b, r]) => { const g = new T.Group(), l = levhaMesh(8.6, 4, r, (c, w, h) => { c.textAlign = 'center'; c.fillStyle = '#fff'; c.font = `440px ${FONT}`; c.fillText(a, w / 2, 560, w - 220); c.fillStyle = SARI; c.font = `380px ${FONT}`; c.fillText(b, w / 2, 1040, w - 220); }); g.add(l); kutu(g, [19, .3, .3], [0, 1.2, -.3], gri); for (const x of [-9.4, 9.4]) kutu(g, [.4, 13, .4], [x, -4.6, -.3], gri); s.add(g); return g; });
  const N = L.length * A + .3;
  return { s, kam, bulanik: 5, kare(t) { L.forEach((g, i) => { const u = (t - i * A) / (A + .25); g.visible = u > 0 && u < 1; g.position.set(0, 3.0, u < .8 ? karis(-75, -14, 1 - Math.pow(1 - Math.max(0, u) / .8, 2.2)) : karis(-14, 4, Math.pow((u - .8) / .2, 2))); }); }, ust(c, t) {
    const g = cikis(t, N, N + .3); if (!g) return; const y = H - 330 + 360 * (1 - g); c.fillStyle = 'rgba(16,19,25,.94)'; c.beginPath(); c.roundRect(W / 2 - 620, y, 1240, 232, 26); c.fill(); c.fillStyle = SARI; c.beginPath(); c.roundRect(W / 2 - 620, y, 200, 232, [26, 0, 0, 26]); c.fill();
    c.save(); c.translate(W / 2 - 520, y + 116); c.rotate(-(t - N) * 5 * (1 - yumusak(t, N + 1.1, N + 1.5))); c.strokeStyle = '#14171c'; c.lineWidth = 20; c.lineCap = 'round'; c.beginPath(); c.arc(0, 0, 50, .5, 5.4); c.stroke(); c.fillStyle = '#14171c'; c.beginPath(); c.moveTo(62, -52); c.lineTo(52, 8); c.lineTo(8, -34); c.fill(); c.restore();
    c.textAlign = 'left'; const ok = t > N + 1.2; c.fillStyle = '#c4cad3'; c.font = '600 46px "Segoe UI"'; c.fillText(ok ? p.nav[1] : p.nav[0], W / 2 - 380, y + 78); c.save(); c.translate(W / 2 - 380, y + 190); if (ok) { const o = zipla(t, N + 1.2); c.scale(o, o); c.fillStyle = '#fff'; c.font = `108px ${FONT}`; c.fillText(p.nav[2], 0, 0, 940); } else { c.fillStyle = '#6d7683'; for (let i = 0; i < 3; i++) { c.globalAlpha = (t * 3 | 0) % 3 === i ? 1 : .35; c.beginPath(); c.arc(24 + i * 64, -24, 17, 0, 7); c.fill(); } } c.restore();
  } };
}
/** Gerçek görüntünün üstüne sırayla gelen iri yazılar.
 * props: satirlar [{metin, bas, son, y, boy, renk}], karart {bas, oran}, izleyen [[sn, sayı], ..], hedef {ad, bas, dol} */
export async function yazilar(p, { sure }) {
  return { ust(c, t) {
    if (p.karart) { c.fillStyle = `rgba(0,0,0,${p.karart.oran * yumusak(t, p.karart.bas, p.karart.bas + .2)})`; c.fillRect(0, 0, W, H); }
    if (p.izleyen) {
      const s = p.izleyen.filter(([a]) => t >= a).at(-1), ilk = s && s[0] === p.izleyen[0][0], v = s && !ilk ? Math.exp(-(t - s[0]) * 4) : 0, g = cikis(t, p.izleyen[0][0], p.izleyen[0][0] + .3);
      if (s) { c.save(); c.translate(W / 2 + 14 * v * Math.sin(t * 90), 190 - 260 * (1 - g)); c.scale(1 + .5 * v, 1 + .5 * v); yaz(c, `${s[1]} KİŞİ İZLİYOR`, 0, 0, 104, v > .15 ? '#ff4334' : '#fff', 'center'); c.restore(); }
    }
    if (p.hedef) {
      const g = cikis(t, p.hedef.bas, p.hedef.bas + .35), d = yumusak(t, p.hedef.dol, p.hedef.dol + .35), x = W / 2 - 520, y = 210 - 330 * (1 - g);
      yaz(c, p.hedef.ad, x, y - 34, 82, '#fff'); yaz(c, `${d > .5 ? 1 : 0} / 1`, x + 1040, y - 34, 82, SARI, 'right');
      c.fillStyle = '#000'; c.fillRect(x - 8, y - 8, 1056, 60); c.fillStyle = '#3a3f47'; c.fillRect(x, y, 1040, 44); c.fillStyle = SARI; c.fillRect(x, y, 1040 * d, 44);
    }
    for (const s of p.satirlar) patla(c, s.metin, W / 2, s.y, s.boy, s.renk ?? '#fff', t, s.bas, s.son ?? sure + 1);
  } };
}
/** Beğenmeyene bakan sığır, sonra bütün yük. props: soru, cevap, son */
export async function bakanSigir(p) {
  const s = new T.Scene(); s.background = new T.Color(0x07080b); s.fog = new T.Fog(0x07080b, 13, 38); const l = new T.SpotLight(0xfff0d6, 900, 60, .5, .6, 1.8); l.position.set(3, 15, 11); l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.target.position.set(0, 1.5, 0); s.add(l, l.target, new T.HemisphereLight(0x9fb6e0, 0x20180f, .55));
  const z = new T.Mesh(new T.PlaneGeometry(120, 120).rotateX(-Math.PI / 2), mat(0x3b3027, 1)); z.receiveShadow = true; s.add(z); const suru = [], KES = 3.75;
  for (let i = 0; i < 23; i++) { const g = sigir(), sr = i === 0 ? 0 : i < 5 ? 1 : i < 11 ? 2 : i < 17 ? 3 : 4, n = [1, 4, 6, 6, 6][sr], k = i - [0, 1, 5, 11, 17][sr]; g.kok.position.set((k - (n - 1) / 2) * (sr ? 2.35 : 0) + (sr % 2 ? 0 : .3 * (sr > 0)), 0, -sr * 3.1); g.kok.visible = i === 0; s.add(g.kok); suru.push(g); }
  const kam = new T.PerspectiveCamera(34, W / H, .1, 200);
  return { s, kam, bulanik: 5, kare(t) {
    const top = t >= KES; suru.forEach((g, i) => { g.kok.visible = !i || top; const kr = [1.15, 2.95, 5.3].some(a => Math.abs(t - a - (i % 5) * .02) < .07); g.kapak.forEach(k => { k.position.y = kr ? .17 : .27; k.scale.y = kr ? 2.2 : 1; }); g.kafa.rotation.set(top ? -.04 : 0, 0, (i % 2 && top ? -1 : 1) * .3 * (top ? yumusak(t, 5.0, 5.25) : yumusak(t, 1.7, 1.95) * (1 - yumusak(t, 2.7, 2.85)))); });
    if (!top) { const u = yumusak(t, 0, KES); kam.position.set(0, karis(3.05, 3.0, u), karis(9.4, 4.5, u)); kam.lookAt(0, karis(2.4, 2.95, u), 0); } else { const u = cikis(t, KES, KES + 1.1); kam.position.set(0, karis(3.4, 7.4, u), karis(6, 16.5, u)); kam.lookAt(0, karis(2.9, 1.7, u), karis(0, -3.6, u)); }
  }, ust(c, t) { patla(c, p.soru, W / 2, H - 70, 150, '#fff', t, .45, 2.0); patla(c, p.cevap, W / 2, H - 70, 190, SARI, t, 2.75, KES); patla(c, p.son, W / 2, H - 56, 190, SARI, t, KES + .75); } };
}
