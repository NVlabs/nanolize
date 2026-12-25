// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// shots.js: what each shot draws at frame K.f. Replace this file; it is the design.
// One function per shot id. Everything is a function of the frame number.
K.ready(function (g) {
  var shots = {
    S1: function () {
      g.fillStyle = '#101418';
      g.fillRect(0, 0, K.W, K.H);
      var t = K.ease(K.span(1, 24));                 // a rule that draws itself in over the first second
      g.fillStyle = '#d8d2c4';
      g.fillRect(K.W * 0.05, K.H * 0.5, K.W * 0.9 * t, K.H / 540);
    }
  };
  if (shots[K.shot]) { shots[K.shot](); } else { K.fail('no shot "' + K.shot + '" in shots.js'); }
});
