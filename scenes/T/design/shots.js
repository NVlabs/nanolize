// Compose at the master size, including when making small proofs.
K.ready(function (g) {
  const D = window.DESIGN;
  const paper = document.createElement('canvas');
  paper.width = K.W;
  paper.height = K.H;
  const ctx = paper.getContext('2d', {willReadFrequently:true});
  ctx.textBaseline = 'alphabetic';
  ctx.fontKerning = 'normal';
  ctx.fillStyle = '#fff';

  // Centre the actual ink from leftmost to rightmost glyph. Preserve the
  // natural spacing and kerning inside each run, including the date.
  function line(ids, y) {
    let pen = 0, left = Infinity, right = -Infinity;
    const runs = ids.map(id => {
      const family = (id === 'date' || id === 'number') ? 'JetBrainsMono' : 'Inter';
      const font = K.font(family, id === 'call' ? 89 : 58);
      let text = K.text(id);
      if (id === 'flight') text += ' ';
      if (id === 'dot') text = ' ' + text + ' ';
      ctx.font = font;
      const m = ctx.measureText(text);
      left = Math.min(left, pen - m.actualBoundingBoxLeft);
      right = Math.max(right, pen + m.actualBoundingBoxRight);
      const x = pen;
      pen += m.width;
      return {font, text, x};
    });
    const start = (K.W - left - right) / 2;
    for (const r of runs) {
      ctx.font = r.font;
      ctx.fillText(r.text, start + r.x, y);
    }
  }
  const first = K.f < 71;
  const opacity = first ? K.ease(Math.min(K.span(0,7), 1-K.span(59,66)))
                        : K.ease(K.span(70,77));
  if (first) {
    line(['call'], 1058);
    line(['flight','number','dot','date'], 1166);
  } else {
    ['film','authors','render','flightRecords','motion','harness']
      .forEach((id,i) => line([id], 832 + i*108));
  }

  // The caption printer applies a separable Gaussian to premultiplied ink.
  // On pure black it suffices to filter coverage, then tint once.
  const x0 = 512, y0 = 720, w = K.W-2*x0, h = K.H-2*y0;
  const pic = ctx.getImageData(x0,y0,w,h);
  const rgba = pic.data;
  const sigma = D.soften;
  const rad = Math.round(3*sigma);
  const weights = Array.from({length:2*rad+1}, (_,i) => Math.exp(-0.5*((i-rad)/sigma)**2));
  const norm = weights.reduce((a,b) => a+b);
  const tmp = new Float32Array(w*h);
  const ink = D.ink.slice(1).match(/../g).map(hex => parseInt(hex,16));
  for (let j=rad; j<w*h-rad; ++j) {
    let a = 0;
    for (let d=-rad; d<=rad; ++d) a += weights[d+rad]*rgba[(j+d)*4+3];
    tmp[j] = a/(255*norm);
  }
  rgba.fill(0);
  for (let j=rad*w; j<(h-rad)*w; ++j) {
    let a=0;
    for (let d=-rad; d<=rad; ++d) a += weights[d+rad]*tmp[j+d*w];
    if (a <= 0) continue;
    // A single fine, neutral grain pattern in the print. It stays in
    // register throughout both holds and leaves the black untouched.
    let u = Math.imul(j ^ (j >>> 16), 0x7feb352d);
    u = Math.imul(u ^ (u >>> 15), 0x846ca68b);
    u ^= u >>> 16;
    const grain = ((u & 65535) + (u >>> 16) - 65535) / 32768;
    const k = opacity*(a/norm)*(1 + grain/ink[0]);
    for (let i=0; i<3; ++i) rgba[4*j+i] = k*ink[i];
    rgba[4*j+3] = 255;
  }
  ctx.putImageData(pic,x0,y0);
  g.fillStyle = '#000';
  g.fillRect(0,0,K.W,K.H);
  g.imageSmoothingQuality = 'high';
  g.drawImage(paper,0,0);
});
