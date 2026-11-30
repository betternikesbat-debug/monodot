# Monodot — brand sheet

An original desktop language *inspired by* the monochrome / dot-matrix / single-red-accent school of
industrial phone UIs. It uses no third-party trademarks, fonts, icons or wallpapers.

## Colour (tokens)
| token    | dark      | light     | role                                          |
|----------|-----------|-----------|-----------------------------------------------|
| void     | `#000000` | `#F4F4F1` | desktop / view background                     |
| carbon   | `#111111` | `#FFFFFF` | tiles, windows                                |
| seam     | `#2A2A2A` | `#D9D9D4` | 1px borders, inactive dots                    |
| ash      | `#8C8C88` | `#6B6B67` | secondary text, labels                        |
| paper    | `#F4F4F1` | `#0B0B0B` | primary text, active dots                     |
| signal   | `#E4202C` | `#D41C27` | the ONE accent: live state, focus, selection  |

Rules: one red thing per surface. No gradients, no shadows; separation comes from 1px seams.

## Type
- **Doto Rounded** (Doto, OFL, Óliver Lalan — ROND=100 instance): dot-matrix display face for clocks, numerals, the wordmark. Never body text.
- **Inter** (OFL): UI and body text. Labels are lowercase, +1px tracking.
- JetBrains Mono: terminal only (functional, not brand).

## Shape
Tiles 24px radius, controls 10px, dots on a 24px grid. Panel is a floating centred dock.

## Signature
**The signal dot.** One red dot that lights only when something is *live*: game mode active, the clock's
seconds colon, the selected item. Everything else is black, white and grey.

## Voice
Terse, lowercase, mechanical. `ready.` · `game mode: on` · `install monodot`.

## Motion
150–200 ms ease-out for UI; the boot splash is the only "moment" (a dot sweeping a 5-dot row).
