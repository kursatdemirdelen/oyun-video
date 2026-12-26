import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { AbsoluteFill, Composition, OffthreadVideo, staticFile, useCurrentFrame, useDelayRender, useVideoConfig } from 'remotion';
import { loadFont } from '@remotion/fonts';
import * as T from 'three';
import { FONT, H, W } from './ortak.js';
import { rota } from './rota.js';
import { foto, gosterge, kaza, levha } from './yol.js';
import { bakanSigir, sonCikis, yazilar } from './abone.js';
import { GECIS } from './gecis.js';

const PARCA = { rota, levha, gosterge, foto, kaza, sonCikis, bakanSigir, yazilar };
const font = loadFont({ family: FONT, url: staticFile('baslik.ttf') });

const Sahne = ({ parca, veri }) => {
  const f = useCurrentFrame(), { fps, durationInFrames } = useVideoConfig(), sure = durationInFrames / fps, t = f / fps;
  const { delayRender, continueRender, cancelRender } = useDelayRender(), ekran = useRef(null), [o, setO] = useState(null), [bekle] = useState(() => delayRender('Sahne kuruluyor', { timeoutInMilliseconds: 120000 }));
  const gecis = parca === 'gecis' ? GECIS[veri.tip] : null, st = gecis?.stil(t, sure);
  useEffect(() => { (async () => {
    await font; const pr = window.devicePixelRatio, r = new T.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    r.setPixelRatio(pr); r.setSize(W, H, false); r.shadowMap.enabled = true; const ara = document.createElement('canvas'); ara.width = W * pr; ara.height = H * pr;
    const sah = await (gecis ? gecis.kur : PARCA[parca])(veri, { sure }); setO({ r, sah, pr });
  })().catch(cancelRender); }, []);
  useLayoutEffect(() => {
    if (!o) return; const c = ekran.current.getContext('2d'), { sah, r, pr } = o; c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, W * pr, H * pr);
    if (sah.kare) { const n = sah.bulanik ?? 1; c.globalCompositeOperation = 'lighter'; c.globalAlpha = 1 / n; for (let i = 0; i < n; i++) { sah.kare(Math.max(0, t + (i / n - .5) * .5 / fps)); r.render(sah.s, sah.kam); c.drawImage(r.domElement, 0, 0, W * pr, H * pr); } c.globalCompositeOperation = 'source-over'; c.globalAlpha = 1; }
    c.setTransform(pr, 0, 0, pr, 0, 0); c.save(); sah.ust?.(c, t); c.restore(); continueRender(bekle);
  }, [o, f]);
  const pr = typeof window === 'undefined' ? 1 : window.devicePixelRatio, vid = { width: '100%', height: '100%', objectFit: 'cover' };
  return <AbsoluteFill>
    {gecis && <><AbsoluteFill style={{ background: '#000', overflow: 'hidden' }}><AbsoluteFill style={st.b}><OffthreadVideo muted src={staticFile(veri.b)} style={vid} /></AbsoluteFill></AbsoluteFill><AbsoluteFill style={{ overflow: 'hidden' }}><AbsoluteFill style={st.a}><OffthreadVideo muted src={staticFile(veri.a)} style={vid} /></AbsoluteFill></AbsoluteFill></>}
    <canvas ref={ekran} width={W * pr} height={H * pr} style={{ position: 'absolute', width: W, height: H }} />
  </AbsoluteFill>;
};
export const Kok = () => <Composition id="Parca" component={Sahne} width={W} height={H} fps={60} durationInFrames={300} defaultProps={{ parca: 'levha', sure: 5, veri: {} }} calculateMetadata={({ props }) => ({ durationInFrames: Math.round(props.sure * 60) })} />;
