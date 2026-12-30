"""The look of the app: the Nilometer direction. Cash is a water level, measured against a mark.

For centuries a stone column on Roda Island told Egypt if the Nile would be too low. The page colours, the font and the
corner radius are in .streamlit/config.toml. This file holds what the theme cannot do: the mark, the level chart and a few
text blocks. Blocks take their text colour from the page, so they work in light and dark mode.

Every function returns plain HTML on one line. Text from files or people always goes through `esc`.
"""
from __future__ import annotations

import base64
import html

WATER, DRY, FALLBACK = "#008C99", "#D64535", "#7A5AC8"  # checked for contrast and colour blindness on both backgrounds
RIVER = "#0B6067"

MARK = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 30 40'><path d='M3 1h24v5h-3v28h3v5H3v-5h3V6H3z' fill='#0B6067'/>"
    "<path d='M9 19h12v15H9z' fill='#5CC4C4'/><path d='M9 9h12v10H9z' fill='#fff'/>"
    "<path d='M9 12h5M9 16h5M9 23h5M9 27h5M9 31h5' stroke='#12312F' stroke-width='1.5'/></svg>"
)
_MARK_URL = "data:image/svg+xml;base64," + base64.b64encode(MARK.encode()).decode()

_LINE = "color-mix(in srgb, currentColor 22%, transparent)"
_SOFT = "color-mix(in srgb, currentColor 78%, transparent)"
_TINT = "color-mix(in srgb, currentColor 6%, transparent)"

CSS = f"""<style>
.block-container {{padding-top: 2.6rem; max-width: 1180px;}}
.mf {{line-height: 1.65; font-variant-numeric: tabular-nums;}}
.mf[dir="rtl"], .mf[dir="rtl"] p {{text-align: right;}}
.mf p {{margin: 0;}}
.mf-brand {{display: flex; align-items: center; gap: 12px; line-height: 1.3; margin-bottom: 6px;}}
.mf-mark {{width: 30px; height: 40px; flex: none; background: url("{_MARK_URL}") center / contain no-repeat;}}
.mf-brand b {{display: block; font-size: 1.25rem;}}
.mf-title {{font-size: clamp(1.7rem, 3.4vw, 2.6rem); line-height: 1.35; font-weight: 700; text-wrap: balance; margin: 6px 0 10px;}}
.mf-sub {{font-size: 1.35rem; line-height: 1.4; font-weight: 700; text-wrap: balance; margin: 18px 0 8px;}}
.mf-lead {{font-size: 1.08rem; max-width: 72ch;}}
.mf-lead + .mf-lead {{margin-top: 8px;}}
.mf-source {{font-size: .86rem; color: {_SOFT}; margin-top: 6px !important;}}
.mf-row {{display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 18px; padding: 11px 0; border-bottom: 1px solid {_LINE};}}
.mf-row span {{min-width: 0; overflow-wrap: anywhere;}}
.mf-row b {{font-weight: 600;}}
.mf-level {{border: 1px solid {_LINE}; padding: 18px 18px 12px; overflow-x: auto;}}
.mf-plot {{position: relative; min-width: 760px;}}
.mf-bars {{position: absolute; inset: 0; display: flex; gap: 6px;}}
.mf-week {{flex: 1 1 0; position: relative;}}
.mf-week > * {{position: absolute; left: 0; right: 0; text-align: center;}}
.mf-num {{font-size: .82rem; line-height: 18px; font-weight: 600;}}
.mf-day {{font-size: .76rem; line-height: 1.35; bottom: 0; color: {_SOFT};}}
.mf-zero {{position: absolute; left: 0; right: 0; border-top: 3px solid currentColor;}}
.mf-week > .mf-safe {{left: -3px; right: -3px; border-top: 2px dashed {_SOFT};}}
.mf-msg {{white-space: normal; padding: 14px 18px; background: {_TINT}; line-height: 1.85; overflow-wrap: anywhere;}}
.mf-rtl {{direction: rtl; text-align: right;}}
.mf-answer {{padding: 16px 20px; margin: 6px 0 14px; line-height: 1.8; background: color-mix(in srgb, {WATER} 12%, transparent);}}
.mf-kpi {{border-top: 3px solid currentColor; padding: 10px 0 14px;}}
.mf-kpi h4 {{margin: 0; padding: 0; font-size: .88rem; font-weight: 500; color: {_SOFT};}}
.mf-kpi p {{margin: 2px 0 0; font-size: 1.3rem; line-height: 1.4; font-weight: 700; font-variant-numeric: tabular-nums;}}
.sev-critical, .sev-warning, .sev-info {{padding: 9px 14px; margin: 6px 0;}}
.sev-critical {{background: color-mix(in srgb, {DRY} 16%, transparent); font-weight: 600;}}
.sev-warning {{background: {_TINT};}}
.st-key-rtl {{direction: rtl; text-align: right;}}
.st-key-rtl [data-testid="stMarkdownContainer"], .st-key-rtl summary {{text-align: right;}}
[class*="st-key-row"] {{border-top: 1px solid {_LINE}; padding-top: 14px;}}
.st-key-card {{border: 1px solid {_LINE}; padding: 22px 26px;}}
[class*="st-key-nav"] [role="radiogroup"] {{gap: 4px; border-bottom: 1px solid {_LINE}; padding-bottom: 10px;}}
.st-key-nav_ar {{direction: rtl;}}
[class*="st-key-nav"] [role="radiogroup"] label {{padding: 8px 16px; margin: 0; border-radius: 4px; min-height: 44px; align-items: center;}}
/* Hides the round radio button: the box just before the label text, in new and older Streamlit. The input stays reachable with the keyboard. */
[class*="st-key-nav"] [role="radiogroup"] label div:has(+ [data-testid="stMarkdownContainer"]),
[class*="st-key-nav"] [role="radiogroup"] label:has([data-testid="stMarkdownContainer"]) > div:not([data-testid="stMarkdownContainer"]):not(:has([data-testid="stMarkdownContainer"])) {{position: absolute; opacity: 0; width: 0; height: 0; margin: 0; overflow: hidden;}}
[class*="st-key-nav"] [role="radiogroup"] label:hover {{background: {_TINT};}}
[class*="st-key-nav"] [role="radiogroup"] label:has(input:checked) {{background: {RIVER}; color: #fff;}}
[class*="st-key-nav"] [role="radiogroup"] label:has(input:checked) * {{color: #fff; font-weight: 600;}}
[class*="st-key-nav"] [role="radiogroup"] label:has(input:focus-visible) {{outline: 3px solid {WATER}; outline-offset: 2px;}}
</style>"""


def esc(text: object) -> str:
    return html.escape(str(text), quote=True).replace("\n", "<br>")


def block(inner: str, lang: str) -> str:
    return f"<div class='mf' dir='{'rtl' if lang == 'ar' else 'ltr'}' lang='{lang}'>{inner}</div>"


def brand(lang: str) -> str:
    first, second = ("مايكروفلو", "MicroFlow AI") if lang == "ar" else ("MicroFlow AI", "مايكروفلو")
    return block(f"<div class='mf-brand'><div class='mf-mark'></div><div><b>{first}</b>{second}</div></div>", lang)


def title(text: str) -> str:
    return f"<div class='mf-title' role='heading' aria-level='1'>{esc(text)}</div>"


def sub(text: str) -> str:
    return f"<div class='mf-sub' role='heading' aria-level='2'>{esc(text)}</div>"


def lead(text: str) -> str:
    return f"<p class='mf-lead'>{esc(text)}</p>"


def source(text: str) -> str:
    return f"<p class='mf-source'>{esc(text)}</p>"


def rows(items: list[tuple[str, str]]) -> str:
    return "".join(f"<div class='mf-row'><span>{esc(label)}</span><b>{esc(value)}</b></div>" for label, value in items)


def message(text: str) -> str:
    """A message as the customer will read it, in the direction of its own language."""
    rtl = any("\u0600" <= ch <= "\u06ff" for ch in text[:40])
    return f"<div class='mf-msg{' mf-rtl' if rtl else ''}'>{esc(text)}</div>"


def level_chart(balances: list[float], days: list[str], safe_mark: float, summary: str, height: int = 200) -> str:
    """One column of water per week. Below the line the column is dry: cash ran out.

    `summary` says the same thing in words, for people who cannot see the chart.
    """
    top = max([0.0, *balances, safe_mark]) or 1.0
    scale = height / top
    depth = min(90.0, max([0.0, *(-b for b in balances)]) * scale)  # a very deep shortage is cut, its number still shows
    base, label = 26 + height, 44
    total = base + 3 + depth + 10 + label
    safe_at, weeks = base - safe_mark * scale, ""
    for value, day in zip(balances, days):
        up, down = max(0.0, value) * scale, min(90.0, max(0.0, -value) * scale)
        number = f"\u2066{'−' if value < 0 else ''}{abs(value) / 1000:,.0f}\u2069"  # the marks keep the minus on the left in Arabic
        number_at = base - up - 20
        safe = "" if number_at - 3 < safe_at < number_at + 21 else f"<div class='mf-safe' style='top:{safe_at:.0f}px'></div>"  # never through a number
        weeks += (
            "<div class='mf-week'>"
            f"<div style='top:{base - up:.0f}px;height:{up:.0f}px;background:{WATER}'></div>"
            f"<div style='top:{base + 3}px;height:{down:.0f}px;background:{DRY}'></div>"
            f"<div class='mf-num' style='top:{number_at:.0f}px'>{number}</div>{safe}"
            f"<div class='mf-day'>{esc(day)}</div></div>"
        )
    return (
        f"<div class='mf-level' role='img' aria-label='{esc(summary)}'><div class='mf-plot' style='height:{total:.0f}px'>"
        f"<div class='mf-bars'>{weeks}</div>"
        f"<div class='mf-zero' style='top:{base}px'></div>"
        "</div></div>"
    )
