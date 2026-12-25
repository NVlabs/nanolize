// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// frame.js: the small frame of a design page. It knows the frame number and nothing about any subject.
//
//   K.f, K.shot         frame number (1 ...) and shot id, from the address: index.html?f=37&shot=S1
//   K.W, K.H            size of the design in its own units (design.json "size"); draw in these units at any window size
//   K.frames            number of frames of this shot
//   K.text(id)          a string of texts.json: every readable text comes from there, never typed into drawing code
//   K.span(a, b)        0 before frame a, 1 after frame b, linear between
//   K.ease(t)           slow in, slow out
//   K.mix(a, b, t)      a + (b - a) * t
//   K.font(family, px)  a canvas font string for a family of design.json
//   K.ready(draw)       loads the fonts of design.json from their files, then calls draw(g) once, with the canvas
//                       context g scaled so that (K.W, K.H) is the lower right corner
// Address options: guide=1 paints the 90 % safe area; clear=1 leaves the background transparent (overlays).
// Nothing here reads a clock: the same address always gives the same picture.
(function () {
  var q = new URLSearchParams(location.search);
  var D = window.DESIGN || {};
  var size = D.size || [3840, 2160];
  var K = window.K = {
    f: Math.max(1, parseInt(q.get('f') || '1', 10)),
    shot: q.get('shot') || ((D.shots || [{}])[0].id || 'S1'),
    W: size[0], H: size[1],
    guide: q.get('guide') === '1',
    clear: q.get('clear') === '1'
  };
  var row = (D.shots || []).filter(function (s) { return s.id === K.shot; })[0] || {};
  K.frames = row.frames || 1;
  K.text = function (id) {
    if (!window.TEXTS || !(id in window.TEXTS)) { K.fail('text "' + id + '" is not in texts.json'); return ''; }
    return window.TEXTS[id];
  };
  K.span = function (a, b) { return b <= a ? (K.f >= b ? 1 : 0) : Math.min(1, Math.max(0, (K.f - a) / (b - a))); };
  K.ease = function (t) { return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
  K.mix = function (a, b, t) { return a + (b - a) * t; };
  K.font = function (family, px, weight) { return (weight || 'normal') + ' ' + px + 'px "' + family + '"'; };
  K.fail = function (why) {              // a fault must be seen in the picture, not found later in a log
    var c = document.getElementById('c'), g = c.getContext('2d');
    K.fault = K.fault || String(why);
    why = K.fault;
    g.save();
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.filter = 'none';
    g.shadowColor = 'transparent';
    g.fillStyle = '#c000c0'; g.fillRect(0, 0, c.width, Math.max(24, c.height * 0.08));
    g.fillStyle = '#fff'; g.font = Math.max(14, c.height * 0.04) + 'px monospace';
    g.textAlign = 'left'; g.textBaseline = 'alphabetic';
    g.fillText('PAGE FAULT: ' + why, 12, Math.max(18, c.height * 0.055));
    g.restore();
  };
  K.ready = function (draw) {
    if (!K.clear) { document.body.className = 'opaque'; }
    var c = document.getElementById('c');
    c.width = window.innerWidth; c.height = window.innerHeight;
    var g = c.getContext('2d');
    var loads = (D.fonts || []).map(function (f) {
      var face = new FontFace(f.family, 'url("' + f.file + '")');
      document.fonts.add(face);
      return face.load();
    });
    Promise.all(loads).then(function () {
      g.setTransform(c.width / K.W, 0, 0, c.height / K.H, 0, 0);
      if (!row.id) { K.fail('shot "' + K.shot + '" is not in design.json'); }
      try { draw(g); } catch (err) { K.fail('the drawing code stopped: ' + err); }
      if (K.guide) {
        g.strokeStyle = 'rgba(0,255,255,0.9)'; g.lineWidth = K.H / 720;
        g.strokeRect(K.W * 0.05, K.H * 0.05, K.W * 0.9, K.H * 0.9);
      }
      if (K.fault) { K.fail(K.fault); }       // again, on top of whatever was drawn after the fault
    }, function (err) { K.fail('a font did not load: ' + err); });
  };
})();
