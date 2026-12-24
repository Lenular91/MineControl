# README pictures

Draws the pictures of [README.md](../../README.md) (French, the home page of the
repository) and [README.en.md](../../README.en.md) (English) into `docs/readme/`:
the banner, the titles, the stalls, the games, the wooden plaques and the sunrise.
Never edit those files: change the code here, then run from the repository root:

    uv run --no-project --with fonttools --with brotli --with uharfbuzz --with numpy --with pillow python tools/readme/build.py

Every sentence is in `texts.py`, in both languages. The build ends with an error
when a README forgets a picture, or gives it an alternative text that is not
exactly what the picture says. The card of a game only shows its name: its rule
goes in the alternative text and in the folded list under the cards.

The scenes of the cards are in `games.py`, and in `duels.py` for the four team games,
with the night and the players of `scene.py`. A card is 144 pixels wide: five in a row
on a computer, two on a phone.

A new screenshot in `docs/images/` gets the same round corners as the others with:

    uv run --no-project --with pillow python tools/readme/frame.py docs/images/server.png

## What GitHub allows

- A picture cannot load anything, so each file holds its pixels and its letters.
- A picture without a `viewBox` keeps its size in pixels at any width: the banner
  and the titles adapt to phones with the style sheet they contain.
- The titles are plain paragraphs, not Markdown headings: a heading made of a
  picture leaves an empty line in GitHub's outline. The `id` that the menu leads
  to goes on the paragraph: on the link inside it, the page would stop at the
  bottom of the picture, with the title hidden behind GitHub's bar.
- A picture without a link gets one to its own file. The drawings have a useful
  link instead, and the screenshots keep this one to be seen in full size.
- The petals fall for less than a minute, then the page costs nothing to show.
  Nothing moves for visitors who ask for reduced motion.

## Fonts

`fonts/` holds two fonts under the SIL Open Font License, reduced to the letters
used here: Kaisei Tokumin ExtraBold for the titles and the signs of the lanterns,
Zen Maru Gothic Bold for the small text. They come from
[google/fonts](https://github.com/google/fonts) (`ofl/kaiseitokumin` and
`ofl/zenmarugothic`). To add a character, reduce the original file again, with
the Japanese signs for Kaisei Tokumin only:

    pyftsubset KaiseiTokumin-ExtraBold.ttf --flavor=woff2 --no-hinting --name-IDs=* \
      --layout-features=kern,liga,palt,lnum,pnum --output-file=kaisei-tokumin.woff2 \
      --unicodes=U+0020-007E,U+00A0-00FF,U+0152,U+0153,U+0178,U+2013,U+2014,U+2018-201E,U+2026,U+202F \
      --text=技入始遊彩守作書
