# Design

We drew two directions and chose the first.

- **The Nilometer (chosen).** For centuries a stone column on Roda Island told Egypt if the Nile would be too low. The app does the same for cash: water in a column is money, and red below the line means it ran out.
- **The Daftar.** Cash as a page of the shop ledger. Warm and familiar, but the owner has to read rows of numbers to see the problem.

## Colours

| Name | Light | Dark | Use |
|---|---|---|---|
| Page | `#EDF3F2` | `#0C2120` | Background |
| Surface | `#FFFFFF` | `#15302E` | Side menu, fields |
| Text | `#12312F` | `#E4EFED` | All text |
| River | `#0B6067` | `#1B7A82` | Main button, open page |
| Link | `#0B6067` | `#7BD0CF` | Links |
| Water | `#008C99` | `#008C99` | Cash above zero, the plan |
| Dry | `#D64535` | `#D64535` | Cash below zero, doing nothing |
| Fallback | `#7A5AC8` | `#7A5AC8` | The fallback line |

`tests/test_design.py` checks the contrast: text at least 4.5 to 1, chart marks at least 3 to 1, in both modes. The three chart colours were also checked for colour blindness. Red is never the only sign: the number has a minus and the column goes below the line.

## Type, spacing, icons

- Alexandria, one family for Arabic and Latin, loaded from Google Fonts. Without internet, the system font is used.
- Spacing steps of 8, 16, 24 and 64 px. Corners of 4 px.
- Google's Material icons, which come with Streamlit. No emoji.

## Words

Plain words, Egyptian Arabic first, no database names. Buttons say what happens: "Approve", "Prepare the plan's messages". Every number stands next to its source and date. All words are in `frontend/words.py`, and a test checks that both languages hold the same facts.

## Audit against the Web Interface Guidelines (Vercel)

| Rule | Result |
|---|---|
| Labels, headings in order, text for the chart | Done. The chart has a full sentence for screen readers |
| Visible keyboard focus | Done for the menu. The rest uses Streamlit's own focus ring |
| Numbers that line up, real minus sign, "…" character | Done |
| Empty pages and long names | Done: the empty page offers the next step, and long names wrap |
| No page-wide sideways scroll at 390 px | Done. Only the chart scrolls, inside its frame |
| Title Case for buttons | Not followed on purpose. Sentence case is easier to read and matches Arabic |
| Confirm before a decision that cannot be undone | **Open.** Approve and Reject act at once. Messages only go to a test outbox today; this must be added before real sending |
| The address shows the open page | **Open.** Streamlit keeps the page in the session. The React version will do this |

Only Today and Approvals are in Arabic and English. The other pages are in English for now.
