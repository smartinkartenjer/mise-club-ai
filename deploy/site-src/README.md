# martinrajs.com source

The site itself is hand-written static HTML and CSS in `../site/`; there is no build step.

`og.html` is the template for the share image. Regenerate `../site/og.png` and the icons with:

```sh
node make-images.cjs
```
