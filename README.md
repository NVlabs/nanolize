# *nanolize* project page

The project page of *nanolize*: https://nvlabs.github.io/nanolize/

This branch (`project-page`) holds the page's sources and the built page. GitHub Pages serves the branch's root as it
is (Settings, Pages: deploy from the branch `project-page`, folder `/`).

The folder `doc/` is the built documentation site, https://nvlabs.github.io/nanolize/doc. Its sources are on the branch
`doc`, whose README says how to build it and how to replace this folder. Nothing else on this branch reads it.

## Change the page

1. Edit the sources (the table below says which file holds what).
2. Build: `python3 dev/versions.py`. It needs Python 3 and no package, and writes `index.html` and
   `results/<repository>/index.html`.
3. Look at it: `python3 -m http.server` in the branch's root, then open `http://localhost:8000/`.
4. Commit the sources and the built pages together and push `project-page`. The page is live about half a minute
   later.

`index.html` and `results/*/index.html` are written by the build: a change made in them by hand is gone with the
next build.

## What is where

| Path | What it is |
| --- | --- |
| `src/base.html` | The whole page: the top bar, usage, the method, the repositories, downstream tasks, the film, the citation. Every colour is a variable. |
| `src/star/` | The first screen: `hero.html` (its structure), `hero.js` (its animation), `theme.css` (the colours and its layout), `meta.json` (the browser title). |
| `src/mark.js`, `src/mark/` | The mark in the top bar: the script that draws it, the picture shown before the script has drawn, and the browser-tab icon. |
| `src/results/` | The page of each repository: `page.html` (the frame), `results.css` (what only these pages have), `live.js` (the demos that can be handled), and a folder for each repository with `meta.json` and `body.html`. |
| `src/fonts/`, `design/` | The three families the page embeds, and the type design they come from: `design/type.css` holds the families, sizes, line heights and letter spacings; `design/fonts/` holds the font files. |
| `dev/versions.py`, `dev/build.py` | The build. Its first lines say what it reads and writes. |
| `index.html`, `results/<repository>/index.html` | The built pages. Each is one self-contained file: its styles, scripts and fonts are inside it. |
| `results/<repository>/img/` | The pictures, films and demo scripts of that repository's page. They are not built: the one copy is here, where it is served from. |
| `img/` | The pictures the homepage shows beside itself: the two QR codes of the Community section and the stills of the film and of the tutorial. |

## Notes

- Every page sends no referrer: the line is `REFERRER` in `dev/build.py`. Search engines may index the pages.
- The film (100 seconds) plays from YouTube: https://www.youtube.com/watch?v=xcmsp6PqqwI. `data-film` in
  `src/base.html` holds the video's id. The section shows a still (`img/film-poster.jpg`) and a button; nothing is
  fetched from YouTube until a visitor asks for the film. The player's frame names its own referrer policy, because
  YouTube's player does not play without a referrer. Its address is `www.youtube.com/embed/`, not
  `youtube-nocookie.com`: where YouTube asks a visitor to sign in before it plays, only the former sees that they
  have. The film has its own subtitles, so the page asks the player to show no captions when the film starts
  (YouTube's automatic ones would lie over them). It asks then only: what a viewer chooses afterwards stands.
  The player takes its title and bar away 3 seconds after the film starts or after the pointer last moved (its
  own number), but keeps them while the pointer rests on one of its buttons, and the click that starts the film
  leaves the pointer on one. So the frame takes no pointer events until the pointer moves again or is pressed.
- The tutorial (3 minutes; the section under the film's statement) plays from YouTube the same way, with the same
  script: https://www.youtube.com/watch?v=M8on5zC0rvE, `data-film` on its own view, the still
  `img/tutorial-poster.jpg` (the video's frame at 101.6 s). One of the two plays at a time: a video that starts, or
  that a visitor starts again in its player, pauses the other one; and a click on one still takes a player that
  has not played yet back to its own still.
- `img/` holds the two QR codes of the Community section (Discord, WeChat). The WeChat group's code is valid for
  seven days from the day it was made: replace `img/wechat-qr.png` with the new one when it runs out.
- The fonts (Source Serif 4, DM Sans, Geist Mono) are under the SIL Open Font License 1.1; see `design/fonts/README.txt`.
