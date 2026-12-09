# tscaps Caption Styles (Extracted)

Extracted from [francozanardi/tscaps](https://github.com/francozanardi/tscaps) (MIT License).
All **55 caption templates** have been compiled from Sass + SVG filter recipes into standalone, standard CSS + expanded SVG `<filter>` documents.

## Directory Layout

```text
caption_styles/tscaps/
├── README.md          # This guide + full template directory
├── catalog.json       # Machine-readable index of all 55 templates
├── animations.json    # 14 reusable caption entrance/exit keyframes
├── fonts.css          # Google Fonts @import + local Komika Axis @font-face
├── fonts.json         # Font stack catalog & Google Fonts mapping
├── LICENSE            # MIT License
├── _assets/           # Shared assets (marker-stroke.png, komika-axis.woff2)
└── templates/         # 55 template folders (<id>/)
    └── <id>/
        ├── style.css          # Compiled standalone CSS
        ├── template.json      # Typography, variants, controls, splitters, alignment
        ├── filters.svg        # (optional) Expanded SVG <filter> definitions
        ├── controls.json      # (optional) CSS variable controls declared in style
        └── animations.json    # (optional) Declared entrance/exit animations
```

## Also Extracted from `tscaps`

- **Interactive Live Explorer:** `preview.html` (all 55 caption templates, 26 animated graphics, 41 motions, 11 transitions, and 51 font families rendered live)
- **Animated Graphics (`graphics/`):** 26 standalone HTML/CSS/JS graphic presets (`comment-card`, `comment-reply`, `contrast`, `follow-card`, `hook-*`, `key-number`, `key-phrase`, `link-card`, `list-item`, `lower-third`, `message-bubble`, `place`, `progress-bar`, `quote`, `section-title`, `speaker-card`, `subscribe`, `text-pill`)
- **Shot Layer Motions & Stage (`layer/`):** 27 shot-layer/camera animations (`layer/animations.json`) and 11 shot transition keyframes (`layer/stage.json`: blur, fade-black, fade-white, flash, glitch, iris, shake, spin, whip, whip-up, wipe)
- **Full Font Catalog (`fonts.css`, `fonts.json`):** 51 font families (50 Google Fonts including multilingual Arabic, Hebrew, Urdu, Bengali, Telugu, Tamil, Thai scripts + local `Komika Axis` in `_assets/komika-axis.woff2`)

## How to Render a Template

1. **Load fonts:** Include `fonts.css` in your HTML/Remotion stylesheet.
2. **Load template CSS & SVG filters:** Inject `templates/<id>/style.css` and, if present, inline `templates/<id>/filters.svg` inside the DOM so `filter: url(#...)` resolves.
3. **Render the caption DOM tree** inside a container with `container-type: size` (so `cqh`/`cqw` units scale relative to video dimensions):

```html
<div class="segment" style="--tscaps-font-family: 'Montserrat';">
  <div class="line">
    <span class="word word-already-narrated">HELLO</span>
    <span class="word word-being-narrated emphasis">WORLD</span>
    <span class="word word-not-narrated-yet">NOW</span>
  </div>
</div>
```

4. **Drive frame-accurate animations & state classes:**
   - Set `--tscaps-font-family` from `catalog.json` (`resolvedFontFamily`) or `fonts.json` (`fontStacks[template.typography.fontStack].latin`).
   - Toggle state classes per frame: `word-not-narrated-yet`, `word-being-narrated`, `word-already-narrated` (and `line-*` equivalents).
   - Semantic emphasis classes used by templates: `.emphasis`, `.entity`, `.accent`.
   - Anchor CSS animations to playback time via negative `animation-delay` variables:
     - `--on-segment-starts`: `segment.start - currentTime` (in seconds, e.g. `-0.12s`)
     - `--on-word-being-narrated-starts`: `word.start - currentTime` (e.g. `-0.05s`)
     - `--line-width-em`: measured line width in `em` (used by `@include fitted-line` templates)

## All 55 Extracted Templates

### Viral (13)

| ID | Name | Font | SVG Filter | Variants | Description |
|---|---|---|---|---|---|
| `apollo` | **Apollo** | Inter | Yes (`filters.svg`) | Silver, Gold, Rose, Ice, Lime | Liquid-chrome caption in the Y2K style: heavy italic Inter uppercase cast in polished silver with a dark horizon line through the letters and a thin ink outline, a bright glint sweeping across each word as it is said; punch words turn to holographic chrome and catch a twinkling sparkle. Flashy, premium look for music, fashion, hype and product reveals. |
| `freya` | **Freya** | Anton | Yes (`filters.svg`) | White, Amber, Cyan, Green, Pink | Heavy condensed Anton uppercase with tight line spacing, a chromatic red-and-cyan glitch burst on entry, no punctuation, and contextual emojis by default. Edgy, energetic look for trends, music and hype content. |
| `ivo` | **Ivo** | Anton | No | Lime, Gold, Aqua, Blossom, Lavender | Condensed Anton uppercase on two label strips: a solid black bar on top overlapped by a crooked lime tape strip, wobbling in. Bold collage, sticker-like look for reviews, lists and announcements. |
| `juno` | **Juno** | Bungee | No | Yellow, Cyan, Green, Pink, Violet | Chunky italic Bungee uppercase with an elastic pop-in bounce and a layered 3D shadow extrusion; the active word turns bright yellow. Loud, retro look for entertainment and hype clips. |
| `lewis` | **Lewis** | Gabarito | No | — | One word at a time in ultra-bold Gabarito with a black outline, popping in fast, with contextual emojis on by default; key words light up cyan and rhythm accents neon green. Fast-paced, high-retention look for shorts and reels. |
| `loki` | **Loki** | Komika Axis | Yes (`filters.svg`) | Yellow, Cyan, Green, Pink, Violet | MrBeast-style comic caption: Komika Axis uppercase with a thick black outline and deep drop shadow, bouncing in elastically, with the active word in bright yellow. High-energy look for gaming, challenges and entertainment. |
| `miso` | **Miso** | Poppins | No | Neon, Traffic light, Red, Cyan, Magenta, Yellow | Two-line karaoke caption: heavy Poppins capitals in white with a thin black edge, two balanced lines where the one being said stands larger than the other, and the word being said lit in colour (neon red, cyan or magenta by caption in Neon, yellow, green or red in Traffic light, one colour in the other presets). Emojis transcription suggested sit in a row above or below the caption, each coming in with a move of its own. Fast and punchy. |
| `naya` | **Naya** | Anton | Yes (`filters.svg`) | Yellow, Cyan, Green, Pink, Violet | Hormozi-style viral caption: bold condensed Anton uppercase with a thick black outline, the active word popping in bright yellow, and animated contextual emojis above the text by default. The go-to look for punchy business, coaching and podcast clips. |
| `pepper` | **Pepper** | Anton | No | Red pill, Blue pill, Green pill, Amber pill, Purple pill | Condensed Anton uppercase on one line with black outlines; a terracotta-orange pill grows behind each word as it is spoken. Bold word-by-word highlight look for viral talking-head clips. |
| `remi` | **Remi** | Caveat | No | Gold, Cyan, Green, Pink, Violet | Large handwritten Caveat script; words snap in one by one with a bouncy rotating pop and turn warm pastel gold as spoken. Friendly, casual look for lifestyle, food and personal vlogs. |
| `ren` | **Ren** | Montserrat | Yes (`filters.svg`) | Green, Red, Cyan, Pink, Orange | Hormozi-style word-by-word caption: heavy Montserrat uppercase with a thick black outline and hard shadow, each word springing in with a bounce the moment it is said; the word being spoken flashes green, punch words and names stay yellow with the punch words a size larger, and animated contextual emojis sit above by default. Maximum-retention look for business, coaching and podcast clips. |
| `tala` | **Tala** | Anton | No | — | Single-line condensed Anton uppercase inside a dark tape strip that flips to high-contrast yellow with black text on emphasized words. Bold, punchy look for hot takes and reactions. |
| `tito` | **Tito** | Bungee | No | Mint, Gold, Pink, Violet, Sky | Chunky retro Bungee display with an isometric drop shadow; words bob in a staggered wave and the active word glows neon mint. Playful arcade look for gaming and fun content. |

### Modern (13)

| ID | Name | Font | SVG Filter | Variants | Description |
|---|---|---|---|---|---|
| `cleo` | **Cleo** | Lora | No | White, Amber, Cyan, Green, Pink | Single-line Lora serif in natural casing with a calm settle-in; quoted speech gets its own color, names turn italic and emphasized words go extra bold. Literary, refined look for book talk, essays and calm narration. |
| `enzo` | **Enzo** | Inter | No | — | Heavy Inter sans in natural casing with a crisp upward shadow; words tagged as emphasis or names switch to a larger italic EB Garamond serif with a glowing accent, so a few words per sentence stand out. Polished, editorial look. |
| `hugo` | **Hugo** | Gabarito | No | — | Bold Gabarito uppercase in balanced two-line blocks; spoken words flash in, with a soft halo bloom and accent color on key words. Confident, modern look for business and motivational clips. |
| `ivy` | **Ivy** | Inter | No | Neon green, Electric blue, Hot pink, Violet, Gold | Short captions of heavy, tightly spaced white Inter, each word fading in the moment it is said; the word of four or more letters the speaker draws out longest lifts onto its own row, in captions chosen so two plain ones fall between, in a larger caption whose words blur into focus, as a neon-green Playfair Display italic with a soft glow, its letters rising into place one after another and overlapping the white words around it. Punchy, editorial look for talking-head hooks, tutorials and creator reels. |
| `margo` | **Margo** | Playfair Display | No | Cream, Gold, Sky, Sage, Rose | Bold Playfair Display serif in warm cream with a fine brown outline and a soft, wide shadow; quotes turn italic in a warm accent and emphasized words go heavier. Editorial and warm, for stories, advice and voice-overs that read like a magazine. |
| `mira` | **Mira** | Montserrat | No | White, Amber, Cyan, Green, Pink | Small Montserrat sans on one line, in lower case, with a thin black outline and a soft shadow; quotes turn italic gold and emphasized words go bold and larger. Light and unobtrusive. |
| `noor` | **Noor** | Anton | No | Gold, Cyan, Blossom, Mint, Violet | Massive single-line Anton uppercase filled with a warm gold gradient and a golden halo glow, settling in softly; quotes turn green and emphasized words go white-gold. Luxurious, premium look for money, luxury and motivation content. |
| `nova` | **Nova** | Poppins | No | Cyber Yellow, Electric Cyan, Lime Green, Hot Pink, Tangerine, Lavender | Two lines of Poppins with a size hierarchy: the first line bright yellow and half again as large as the white second, both rising in from a blur. Bold, headline-like look. |
| `rhea` | **Rhea** | Montserrat | No | White, Yellow, Cyan, Pink, Green | Two-line Montserrat sans in natural casing with a soft shadow; the line being spoken is bold and the other light, so the weight follows the speaker down the caption. Calm, modern look for interviews and podcasts. |
| `sara` | **Sara** | IM Fell English | No | — | Antique IM Fell English serif with a soft layered glow; words fade in gently and emphasized ones grow 1.4x. Literary, old-book mood for history, poetry or narrated stories. |
| `selene` | **Selene** | Montserrat | No | White, Sand, Ice, Sage, Rose | Clean Montserrat sans on one line inside a translucent frosted-glass capsule that blurs the footage behind it. Soft, premium look that stays legible over busy video. |
| `sol` | **Sol** | Montserrat | No | Yellow Glow, Electric Cyan, Hot Pink, Lime Neon, Tangerine | Two-line pairing: a thin minimal Montserrat line on top and a larger golden handwritten Kalam script below, with a warm glow and a bouncy pop-in. Warm, personal look for lifestyle, travel and wellness. |
| `suki` | **Suki** | Inter | No | Mixed, White, Peach, Coral, Lavender | Small white Inter words shown one at a time low in the frame, sliding in with a sideways blur, while the punch word of each phrase drops in at the top of the frame in heavy, tightly spaced Inter that blends into the footage, the words said before it tucked small over its left edge; names and numbers blend the same way. Editorial, premium look for talking-head stories, vlogs and lifestyle reels. |

### Magazine (11)

| ID | Name | Font | SVG Filter | Variants | Description |
|---|---|---|---|---|---|
| `aris` | **Aris** | Inter | No | — | Small white Inter in natural casing, one or two words at a time, with the punch word of a sentence in italic yellow, or alone and large when it is a caption by itself. The hook and the key phrases take the frame over: huge heavy uppercase stacked tight and left-aligned, each word clicking in as it is said. Editorial, high-energy look for talking-head reels, opinions and advice. |
| `cora` | **Cora** | Inter | No | — | Bold off-white Inter on one line, with the occasional caption set as a cover poster wherever one of its words can carry it: tight black-weight Inter around that word, huge, in Fraunces italic with a yellow-to-orange gradient, each word appearing as it is said. The stressed word between posters in warm yellow. Loud, warm magazine-cover look for talking-head videos; needs no tags. |
| `edie` | **Edie** | Inter | No | — | Quiet one-line white Inter for most of the video, with the hook and the key lines set whole as an editorial poster: tight heavy Inter around one huge Fraunces italic word, each word appearing as it is said. Magazine-cover look for talking-head videos. |
| `elio` | **Elio** | Bebas Neue | No | — | Tall condensed Bebas Neue uppercase stacked 2 to 6 lines in the middle of the frame; words rise in as spoken, with size and weight boosts on emphasized terms. Big poster-style look for punchy talking-head reels, announcements and motivational clips. |
| `ezra` | **Ezra** | Inter | No | — | Small light Inter, left-aligned, with one word per caption set as an oversized bold Playfair Display serif across the frame's width; words scale in and the big word slides in from the left. Editorial, magazine look. |
| `levi` | **Levi** | Anton | No | — | Heavy Anton uppercase in a tall narrow column of 4 to 8 stacked lines down the left side, with a subtle vertical gradient and soft shadow, fading in line by line. Dramatic poster look for quotes, opinions and storytelling. |
| `luca` | **Luca** | Caveat | No | — | Handwritten Caveat script with the closing word set as an oversized bold Anton uppercase that blends into the footage; lines slide in at pauses with a soft shadow. Artistic, scrapbook look for vlogs, travel and personal stories. |
| `luna` | **Luna** | Poppins | No | — | Bold Poppins uppercase anchored on the upper left, using a difference blend that cuts a negative of the video through the letters; words reveal with a crisp vertical rise. Striking, design-led look for fashion, design and creator reels. |
| `milo` | **Milo** | Lobster | No | — | Retro Lobster script paired with an oversized bold Anton uppercase word that inverts the footage beneath it; lines slide in from opposite sides after pauses. Bold, stylized look for lifestyle reels, vlogs and storytelling. |
| `pastor` | **Pastor** | Manrope | No | — | Single-line gold Manrope sans that switches to giant Anton uppercase placed behind the person on screen, spanning the frame width, wherever the scene allows it. Cinematic, magazine-cover look for talking-head reels and storytelling. |
| `vida` | **Vida** | EB Garamond | No | — | Small cream EB Garamond italic for most of the video, with the hook and the key lines set whole as a film poster: a line of Garamond italic and one word in huge Anton uppercase, the caption's last or else its first, each word appearing as it is said. Where the person stays steady in the shot, a poster that ends on its big word rises to the top of the frame and passes behind them, like a magazine masthead; elsewhere it sits in the lower half. Cinematic look. |

### Classic (10)

| ID | Name | Font | SVG Filter | Variants | Description |
|---|---|---|---|---|---|
| `ada` | **Ada** | Poppins | No | Light, Dark, Blue, Yellow, Red | Single-line bold Poppins inside an opaque light-grey rounded pill; upcoming words wait in soft grey and turn near-black as spoken. Bright, tidy business look for presentations and LinkedIn-style clips. |
| `anya` | **Anya** | Playfair Display | No | Cream, Sky, Mint, Blush, Lilac | Bold italic Playfair Display serif in natural casing, warm cream with a subtle shadow, spoken words pulsing to a gentle gold. Elegant look for beauty, fashion and storytelling. |
| `dot` | **Dot** | Montserrat | Yes (`filters.svg`) | White, Black, Red, Yellow, Cyan | TikTok-style text box: Montserrat in natural casing on a rounded white box that hugs every line and flows between lines of different lengths with smooth inner curves, like the app's own text background; words still to come wait in grey and turn black as they are said. Native, familiar look for storytimes, POVs and talking heads. |
| `kel` | **Kel** | JetBrains Mono | No | Blue, Purple, Teal, Orange, Green | JetBrains Mono monospace on dark rounded strips like a code editor; the active word turns syntax blue and peak emphasis words get a deep navy background. Developer look for coding and tech tutorials. |
| `nina` | **Nina** | Inter | No | — | Lyrics-style caption like a music app's sing-along view: large heavy Inter in natural casing, left-aligned, with the words still to come half-transparent and each word filling to solid white as it is said, lifting slightly and glowing while it is spoken. Clean, immersive look for music, storytelling, voiceovers and aesthetic vlogs. |
| `otto` | **Otto** | Inter | No | Gold, Cyan, Green, Pink, Violet | Standard broadcast closed-caption style: Inter in natural casing inside a rounded black pill, spoken words highlighted in warm gold. Clear, neutral look for accessibility-first and informational videos. |
| `pippa` | **Pippa** | Poppins | No | Yellow, Green, Blue, Orange, Lilac | Highlighter-pen caption: bold Poppins in natural casing, white with a soft shadow, with a yellow marker stroke sweeping behind each word exactly as it is said and the letters turning to ink as it passes, so a finished caption reads like a highlighted line in a textbook; punch words and names are marked in pink. Clear, studious look for tutorials, explainers and educational clips. |
| `theo` | **Theo** | Inter | No | Gold, Cyan, Green, Pink, Violet | Broadcast-style karaoke subtitle on a translucent dark backplate: upcoming words dimmed grey, the active word gold, past words white. Familiar, highly readable look for interviews, tutorials and long talks. |
| `vera` | **Vera** | Inter | No | Blue pill, Pink pill, Green pill, Amber pill, Purple pill | Professional Inter subtitle on a translucent dark strip, with a vibrant blue pill landing behind the active word. Clean corporate look for business, product and educational videos. |
| `yuki` | **Yuki** | Inter | No | White, Amber, Cyan, Green, Pink | Plain white Inter subtitles, whole sentences in natural casing, with a subtle drop shadow and a gentle fade-in. Minimal, like a film's subtitles. |

### Lab (8)

| ID | Name | Font | SVG Filter | Variants | Description |
|---|---|---|---|---|---|
| `bean` | **Bean** | Bangers | No | Yellow, Cyan, Pink, Lime, Paper | Comic-book caption: Bangers lettering in black ink inside a tilted yellow narration box with a thick ink border, a halftone dot screen and a hard offset shadow, slamming in panel by panel; the word being spoken turns red and punch words burst out as white sound-effect lettering. Fun, high-energy look for gaming, storytelling, reactions and kids content. |
| `boba` | **Boba** | Nunito | Yes (`filters.svg`) | Pink, Blue, Green, Purple, Orange | Die-cut sticker caption: chunky rounded Nunito in lowercase, each word a hot-pink sticker with a thick rounded white border and a soft lifted shadow, slapped onto the frame at a playful tilt the moment it is said; punch words land bigger in ink and emojis ride along inside the sticker. Cute, playful look for lifestyle, food, travel and kids content. |
| `iris` | **Iris** | Righteous | Yes (`filters.svg`) | Pastel, Warm, Cool, Meadow, Blossom | Retro Righteous display with heavy black outlines over a watercolor marker-stroke backdrop cycling through pastel colors. Hand-made, colorful look for creative, kids and craft content. |
| `lena` | **Lena** | Inter | No | Blue, Rose, Green, Ember, Violet | Blue iOS-style chat bubbles with tails stacked on the left of the screen, each line springing up like a new message, with emojis and italic quotes. Playful text-message look for stories, dialogues and reactions. |
| `lyra` | **Lyra** | Bricolage Grotesque | No | Prism, Sunset, Ice, Neon, Ember | Single-line heavy Bricolage Grotesque with an animated multi-color gradient shimmering through the letters in pastel and neon palettes. Vibrant, eye-catching look for music, beauty and creative content. |
| `nyx` | **Nyx** | VT323 | No | Green, Amber, Cyan, Magenta, Violet | A floating retro terminal window with a title bar and traffic-light dots; glowing green VT323 pixel text types out letter by letter with a block cursor. Hacker-style novelty look for tech and retro content. |
| `pico` | **Pico** | JetBrains Mono | No | Silver, Sand, Sky, Sage, Butter | A floating code-editor window with a title bar, traffic-light dots and line numbers; JetBrains Mono text types out letter by letter behind a thin blinking caret. Novelty look for programming and tech content. |
| `ziggy` | **Ziggy** | Comfortaa | No | Pink, Blue, Green, Purple, Orange | Neon-sign caption: rounded monoline Comfortaa glowing like bent glass tubing, every word waiting dim and unlit until it is said, then flickering on with a buzz of light and staying lit; the word being spoken burns white-hot and punch words glow in a second neon color. Glowing after-dark look for music, gaming, nightlife and aesthetic edits. |
