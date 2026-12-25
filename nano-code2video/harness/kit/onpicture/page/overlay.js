// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// overlay.js: paints frame ?f=N of a layout that onpic.py computed. It decides nothing: places, exposure and the
// end of every line come from layout.js. The background stays clear; the picture carries straight alpha.
(function () {
  var L = window.LAYOUT;
  var f = String(Math.max(1, parseInt(new URLSearchParams(location.search).get('f') || '1', 10)));
  var c = document.getElementById('c');
  c.width = window.innerWidth; c.height = window.innerHeight;
  var g = c.getContext('2d');
  function fail(why) {
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
    g.fillStyle = '#c000c0'; g.fillRect(0, 0, c.width, Math.max(24, c.height * 0.08));
    g.fillStyle = '#fff'; g.font = Math.max(14, c.height * 0.04) + 'px monospace';
    g.fillText('PAGE FAULT: ' + why, 12, Math.max(18, c.height * 0.055));
  }
  if (!L) { fail('no layout'); return; }
  var loads = (L.fonts || []).map(function (ft) {
    var face = new FontFace(ft.family, 'url("' + ft.file + '")');
    document.fonts.add(face);
    return face.load();
  });
  Promise.all(loads).then(function () {
    g.setTransform(c.width / L.size[0], 0, 0, c.height / L.size[1], 0, 0);
    (L.items || []).forEach(function (it) {
      var v = it.per[f];
      if (!v || v.o <= 0) { return; }
      g.globalAlpha = v.o;
      g.fillStyle = it.ink; g.strokeStyle = it.ink;
      g.font = it.px + 'px "' + it.font + '"';
      g.textBaseline = 'alphabetic';
      it.lines.forEach(function (line, i) { g.fillText(line, v.x, v.y + it.ascent + i * it.leading); });
      if (v.end) {
        g.lineWidth = L.style.line_px; g.lineCap = 'butt';
        g.beginPath(); g.moveTo(v.edge[0], v.edge[1]); g.lineTo(v.end[0], v.end[1]); g.stroke();
        g.beginPath(); g.arc(v.end[0], v.end[1], L.style.point_px / 2, 0, 2 * Math.PI); g.fill();
      }
    });
    g.globalAlpha = 1;
  }, function (err) { fail('a font did not load: ' + err); });
})();
