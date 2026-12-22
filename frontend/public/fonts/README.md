# Font of the titles (ADR 0057)

`kaisei-tokumin-latin.woff2` is Kaisei Tokumin ExtraBold 5.003 by Font-Kai,
under the SIL Open Font License 1.1 (`OFL.txt`, no reserved font name). It
writes MineControl's name and, in the Hanami theme, the page titles. The rest
of the interface keeps the fonts of Windows. Nothing is loaded from the
Internet.

Copied on 2026-12-22 from
https://github.com/google/fonts/blob/main/ofl/kaiseitokumin/KaiseiTokumin-ExtraBold.ttf
(4.5 MB, mostly Japanese), then reduced to the Latin letters with fonttools:

```
pyftsubset KaiseiTokumin-ExtraBold.ttf --flavor=woff2 --no-hinting --name-IDs='*'
  --layout-features=kern,liga,palt,lnum,tnum,pnum
  --unicodes=U+0020-007E,U+00A0-017F,U+0192,U+02C6,U+02DA,U+02DC,U+2013,U+2014,U+2018-201E,U+2022,U+2026,U+202F,U+2039,U+203A,U+20AC,U+2212
```

A letter outside this list, in a server's name for instance, falls back to the
font of Windows.
