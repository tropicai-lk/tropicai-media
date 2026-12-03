# Tropicai video maker

`python3 tools/make_video.py spec.json out.mp4` renders a 1080x1920, 30fps, about 12s animated promo:

1. Hook: gold ring reveal, the hook pops in word by word over the photo with a slow zoom.
2. Two beats (Expose, Prove): a label pill and a short line each, 2s per beat.
3. Show: floating product card, product name pill, price sticker, footer line.
4. Sell: green ring wipe, logo, ORDER NOW, tropicai.net typed and underlined.

Spec keys:
- `photo` (path under `photos/`), optional `card_photo`
- `hook` (max about 8 words), `beats` (0 to 2 lines, max about 9 words each), optional `labels` (e.g. "THE SHORTCUT", "THE REAL ONE")
- `product`, `price` (e.g. "Rs 1,850", or empty to hide the sticker), optional `footer`
- `theme`: gold, festive (Christmas red), fresh (sodas green), amber (treacle and jaggery)
- `music`: optional path under `music/` (mp3 or m4a, original or royalty free only). Without it the video is silent.

Needs python3 with Pillow and ffmpeg. Fonts and logo are in this repo, so it runs anywhere.
