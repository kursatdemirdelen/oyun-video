// Rota haritası: gerçek yükseklik verisi (Terrain Tiles) üstünde güzergâh ve tır.
import * as T from 'three';
import { H, W, doku, isik, karis, mat, oran, resim, sinir, tir, tuval, yaz, yumusak, SARI } from './ortak.js';

const N = 1024, YUK = .3;  // 1000 m = YUK birim
const RENK = [[0, [98, 128, 66]], [500, [92, 122, 60]], [1200, [74, 98, 54]], [1800, [104, 104, 72]], [2300, [124, 116, 104]], [2750, [178, 180, 184]], [3100, [244, 247, 251]], [5000, [255, 255, 255]]];
const ara = h => { for (let i = 1; i < RENK.length; i++) if (h <= RENK[i][0]) { const [a, p] = RENK[i - 1], [b, q] = RENK[i], f = (h - a) / (b - a); return p.map((c, n) => karis(c, q[n], f)); } return RENK.at(-1)[1]; };

/** props: harita {dosya, zoom, x, y, karo}, guzergah [[boylam, enlem]], noktalar [{ad, konum}], bas/son 0..1, km [ilk, son], hedef, genelBakis */
export async function rota(p, { sure }) {
  const { dosya, zoom, x: kx, y: ky, karo } = p.harita, BOY = 40, br = BOY / karo, orta = karo / 2;
  const im = await resim(dosya), v = tuval(im.width, im.height, c => c.drawImage(im, 0, 0)).getContext('2d').getImageData(0, 0, im.width, im.height).data, M = im.width;
  const Y = new Float32Array(M * M); for (let i = 0; i < M * M; i++) Y[i] = v[i * 4] * 256 + v[i * 4 + 1];
  const or = (x, y) => { x = sinir(x, 0, M - 1.001); y = sinir(y, 0, M - 1.001); const a = x | 0, b = y | 0, u = x - a, w = y - b, k = b * M + a; return karis(karis(Y[k], Y[k + 1], u), karis(Y[k + M], Y[k + M + 1], u), w); };
  const yuk = (x, z) => or((x / BOY + .5) * M, (z / BOY + .5) * M) / 1000 * YUK;
  const xz = ([lo, la]) => { const n = 2 ** zoom; return [((lo + 180) / 360 * n - kx - orta) * br, ((1 - Math.asinh(Math.tan(la * Math.PI / 180)) / Math.PI) / 2 * n - ky - orta) * br]; };
  const s = new T.Scene(), ufuk = 0xbfd3e6; s.fog = new T.Fog(ufuk, 16, 62);
  s.background = doku(tuval(16, 512, (c, w, h) => { const g = c.createLinearGradient(0, 0, 0, h); g.addColorStop(0, '#5f92c9'); g.addColorStop(.55, '#bfd3e6'); g.addColorStop(1, '#bfd3e6'); c.fillStyle = g; c.fillRect(0, 0, w, h); }));
  const gunes = isik(s, { gunes: 3.5, ortam: .95, yon: [-14, 12, -9], alan: 24 });
  const g = new T.PlaneGeometry(BOY, BOY, N - 1, N - 1).rotateX(-Math.PI / 2), pz = g.attributes.position.array;
  for (let i = 0; i < pz.length; i += 3) pz[i + 1] = yuk(pz[i], pz[i + 2]); g.computeVertexNormals();
  const R = 4096, renk = tuval(R, R, c => {
    const d = c.createImageData(R, R), q = M / R;
    for (let j = 0; j < R; j++) for (let i = 0; i < R; i++) {
      const x = i * q, y = j * q, h = or(x, y), eg = Math.hypot(or(x + 1, y) - or(x - 1, y), or(x, y + 1) - or(x, y - 1)) / 480, pr = ((i * 73856093 ^ j * 19349663) & 255) / 255 - .5;
      const r = ara(h + pr * 90 - (h > 2300 ? eg * 420 : 0)), kaya = sinir((eg - .75) * 1.1, 0, .5) * (h > 900 ? 1 : 0), k = (j * R + i) * 4;
      for (let n = 0; n < 3; n++) d.data[k + n] = karis(r[n], [108, 101, 92][n], kaya) + pr * 9; d.data[k + 3] = 255;
    } c.putImageData(d, 0, 0);
  });
  const zemin = new T.Mesh(g, new T.MeshStandardMaterial({ map: doku(renk), roughness: .95 })); zemin.receiveShadow = zemin.castShadow = true; s.add(zemin);

  const duz = new T.CatmullRomCurve3(p.guzergah.map(k => { const [x, z] = xz(k); return new T.Vector3(x, 0, z); }), false, 'centripetal'), K = 900;
  const nk = duz.getSpacedPoints(K).map(o => { let h = 0; for (const [a, b] of [[0, 0], [.09, 0], [-.09, 0], [0, .09], [0, -.09]]) h = Math.max(h, yuk(o.x + a, o.z + b)); return o.setY(h + .05); });
  for (let k = 0; k < 14; k++) for (let i = 1; i < K; i++) nk[i].y = Math.max((nk[i - 1].y + nk[i].y + nk[i + 1].y) / 3, yuk(nk[i].x, nk[i].z) + .04);
  const eg = new T.CatmullRomCurve3(nk), DI = 2400, serit = (gen, renk2, ekY) => {  // yola yatık şerit
    const ps = [], ix = []; for (let i = 0; i <= DI; i++) { const o = eg.getPointAt(i / DI), t = eg.getTangentAt(i / DI), n = new T.Vector3(-t.z, 0, t.x).normalize().multiplyScalar(gen); ps.push(o.x + n.x, o.y + ekY, o.z + n.z, o.x - n.x, o.y + ekY, o.z - n.z); if (i < DI) { const a = i * 2; ix.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); } }
    const b = new T.BufferGeometry(); b.setAttribute('position', new T.Float32BufferAttribute(ps, 3)); b.setIndex(ix); b.computeVertexNormals();
    const m = new T.Mesh(b, new T.MeshBasicMaterial({ color: renk2, side: T.DoubleSide })); s.add(m); return m;
  };
  serit(.105, 0xffffff, .012); serit(.07, 0x9aa3ad, .02); const yol = serit(.075, 0xe3121c, .03);
  const t3 = tir(), t = new T.Group(); t3.kok.position.x = 3.6; t.add(t3.kok); t.scale.setScalar(.095); s.add(t);
  const adlar = p.noktalar.map(n => {
    const [x, z] = xz(n.konum), y = yuk(x, z), c = tuval(1400, 300, (k, w, h) => yaz(k, n.ad, w / 2, h - 60, 200, '#fff', 'center'));
    const e = new T.Sprite(new T.SpriteMaterial({ map: doku(c), depthTest: false, transparent: true, fog: false })); e.center.set(.5, 0); e.renderOrder = 9; e.position.set(x, y + .62, z); s.add(e);
    const d = new T.Mesh(new T.CylinderGeometry(.012, .012, .6, 8), new T.MeshBasicMaterial({ color: 0xffffff })); d.position.set(x, y + .3, z); s.add(d);
    const b = new T.Mesh(new T.SphereGeometry(.11, 24, 18), mat(0xffffff, .3, 0, { emissive: 0xffffff, emissiveIntensity: .3 })); b.position.set(x, y + .06, z); s.add(b); return e;
  });
  const kam = new T.PerspectiveCamera(38, W / H, .05, 160), genis = new T.Box3().setFromPoints(nk).getCenter(new T.Vector3()), yum = new T.CatmullRomCurve3(eg.getSpacedPoints(24));
  const uca = p.genelBakis ? Math.min(2.6, sure * .28) : 0, giris = Math.min(1.4, sure * .2);
  const ilerleme = z => karis(p.bas, p.son, yumusak(z, .45, sure - uca - (uca ? 0 : .5)));
  return { s, kam, bulanik: 10, kare(z) {
    const f = ilerleme(z), q = eg.getPointAt(f), ta = eg.getTangentAt(f), son = uca ? yumusak(z, sure - uca, sure - .5) : 0, b = yum.getPointAt(sinir(f, .02, .98));
    yol.geometry.setDrawRange(0, Math.max(0, Math.floor(DI * f)) * 6); t.position.copy(q).y += .035; t.rotation.set(0, Math.atan2(-ta.z, ta.x), Math.asin(sinir(ta.y, -.5, .5)), 'YXZ');
    const gir = 1 - yumusak(z, 0, giris), uz = karis(karis(p.uzak ?? 6, 11, gir), 30, son), ac = karis(-.75 + f * .5, -1.45, son), hd = new T.Vector3(karis(b.x, genis.x, son), karis(b.y, .3, son), karis(b.z, genis.z, son));
    const yk = karis(.8, 1.18, son); kam.position.set(hd.x + Math.sin(ac) * uz * Math.cos(yk), hd.y + uz * Math.sin(yk), hd.z + Math.cos(ac) * uz * Math.cos(yk));
    kam.position.y = Math.max(kam.position.y, yuk(kam.position.x, kam.position.z) + 1); kam.lookAt(hd); gunes.target.position.copy(hd).multiplyScalar(.6);
    gunes.position.set(gunes.target.position.x - 14, 12, gunes.target.position.z - 9); for (const e of adlar) { const o = kam.position.distanceTo(e.position) * .062; e.scale.set(o * 4.667, o, 1); }
  }, ust(c, z) {
    const f = oran(ilerleme(z), p.bas, p.son || 1), a = yumusak(z, .2, .6); c.globalAlpha = a;
    yaz(c, p.hedef, 84, H - 172, 64, '#fff'); yaz(c, `${Math.round(karis(p.km[0], p.km[1], f)).toLocaleString('tr')} KM`, 84, H - 62, 116, SARI); c.globalAlpha = 1;
  } };
}
