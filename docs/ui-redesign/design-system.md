# PillPoint UI redesign

## Before review

Captured desktop and mobile states are in `docs/ui-redesign/before/`.

- The public landing page reads like a familiar SaaS landing template: generic capsule artwork, soft green on warm gray, and a large decorative card competing with medicine search.
- Results carry useful details but the type and tags are too small. Price, pharmacy, stock, confirmation time, open state, call and reserve all compete at once. The map and cards feel like separate blocks rather than one comparison task.
- Search results occupy a very long mobile page; sorting and map controls need more distinct grouping. Focus, loading and error treatments rely on generic boxes.
- Login repeats the same pale mint and rounded card language, so the pharmacy workspace is not visually distinct. Error text is easy to miss.
- Dashboard summary cards and inventory use many compact labels, tiny type and thin borders. The table actions compete with the data. Low stock and old data need clearer priority.
- English/Amharic layout was captured, but the prior visual hierarchy did not account enough for Amharic's larger line-height and wrapping.

## Design system

- **Palette:** deep teal `#123B3A` for trust and primary actions; clear green `#176B5B` for links and positive stock; saffron `#F2B544` for the signature accent and attention; warm paper `#F7F4EA`; white surfaces; ink `#172A2B`; muted text `#526769`; danger `#A43F35`; confirmed `#176B5B`; pending/low `#80520A`; expired/rejected `#A43F35`.
- **Contrast:** body copy uses ink or muted text against white/paper. Interactive focus uses a visible 3px saffron/teal outline. Statuses use text and shape as well as color.
- **Typography:** local Noto Sans variable fonts for Latin and Ethiopic. The Ethiopic face is declared only for the Ethiopic character range. Body starts at 16px; supporting labels at 13–14px; compact data never below 12px. Amharic headings use normal tracking and generous line height.
- **Spacing:** 4px base rhythm; content max width 1200px; card padding 20–24px desktop and 16px mobile; 12–16px control gaps; 24–32px section gaps.
- **Surfaces:** square-ish 10–16px radii, strong edge contrast and restrained shadows. The public search gets first visual priority. Result cards share a baseline, price and availability lead, action buttons stay grouped.
- **Controls:** 44px minimum touch height; explicit hover, focus-visible, pressed, disabled and busy states. Labels remain visible when inputs contain values.
- **Icons:** use text labels and small CSS shapes already present; no icon package or remote icon font is added. Decorative symbols are hidden from assistive tech when adjacent text names the action.
- **Motion:** short result entrance, button press and modal transitions. No looping animation. All motion is disabled under `prefers-reduced-motion`.

## Implementation boundaries

This redesign changes client HTML/CSS/JavaScript presentation and accessibility only. API paths, request payloads, database models, authorization and business rules are unchanged. Fonts are bundled from Noto Sans and Noto Sans Ethiopic under the SIL Open Font License; the license text is in `client/assets/fonts/OFL.txt`.
