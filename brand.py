"""HYDRA brand artwork (original SVG): logo mark and the hero illustration.

The illustration tells HYDRA's core idea: rain falls upstream in the mountains,
the sky is clear where people are, and the water travels down the wadi.
"""
from html import escape


def logo_svg(size: int = 34) -> str:
    return f"""<svg width="{size}" height="{size}" viewBox="0 0 40 40" role="img" aria-label="HYDRA">
  <path d="M20 3 C20 3 7 18 7 26 a13 13 0 0 0 26 0 C33 18 20 3 20 3Z" fill="#145374"/>
  <path d="M12 26 q4 -3 8 0 t8 0" stroke="#36B9D8" stroke-width="2" fill="none" stroke-linecap="round"/>
  <path d="M13.5 31 q3.25 -2.5 6.5 0 t6.5 0" stroke="#36B9D8" stroke-width="2" fill="none" stroke-linecap="round" opacity=".7"/>
  <path d="M15 21 q2.5 -2 5 0 t5 0" stroke="#36B9D8" stroke-width="2" fill="none" stroke-linecap="round" opacity=".45"/>
</svg>"""


def sidebar_brand(subtitle: str) -> str:
    return (f'<div class="brand">{logo_svg()}<div><div class="brand-name">HYDRA</div>'
            f'<div class="brand-sub">{escape(subtitle)}</div></div></div>')


def hero_illustration(lbl_rain: str, lbl_clear: str, lbl_flow: str) -> str:
    rain = "".join(
        f'<line class="rain" x1="{x}" y1="{y}" x2="{x - 5}" y2="{y + 12}" style="animation-delay:{d}s"/>'
        for x, y, d in [(80, 82, 0), (98, 86, .5), (116, 82, 1.1), (134, 86, .3), (150, 80, .8),
                        (90, 100, 1.4), (126, 104, .6), (144, 100, 1.7), (108, 106, 1.0)])
    return f"""<svg class="hero-art" viewBox="0 0 440 280" role="img" aria-label="{escape(lbl_rain)} / {escape(lbl_clear)}">
  <defs>
    <linearGradient id="hg-ground" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0E3D5C" stop-opacity=".9"/><stop offset="1" stop-color="#0E3D5C" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="hg-mtn" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#2A7FA6" stop-opacity=".75"/><stop offset="1" stop-color="#1B6487" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <!-- mountains (upstream catchment) -->
  <path d="M20 230 L78 128 L120 168 L172 104 L236 186 L268 160 L330 230Z" fill="url(#hg-mtn)"/>
  <path d="M0 270 C40 210 90 190 150 188 C230 186 300 222 440 236 L440 280 L0 280Z" fill="url(#hg-ground)"/>
  <!-- rain cloud over the mountains -->
  <g class="cloud">
    <ellipse cx="112" cy="62" rx="48" ry="18" fill="#E6F4F9"/>
    <ellipse cx="88" cy="56" rx="24" ry="17" fill="#E6F4F9"/>
    <ellipse cx="132" cy="50" rx="26" ry="19" fill="#E6F4F9"/>
  </g>
  {rain}
  <!-- clear sky downstream -->
  <circle cx="372" cy="58" r="20" fill="#FBBF24" opacity=".9"/>
  <circle cx="372" cy="58" r="30" fill="#FBBF24" opacity=".15"/>
  <!-- the wadi: water travelling from the mountains to people -->
  <path d="M150 160 C190 190 210 200 250 214 S330 238 368 246" stroke="#0B2A40" stroke-width="10" fill="none" stroke-linecap="round" opacity=".6"/>
  <path class="flow" d="M150 160 C190 190 210 200 250 214 S330 238 368 246" stroke="#36B9D8" stroke-width="4" fill="none" stroke-linecap="round"/>
  <!-- people / site -->
  <path d="M372 222 c-8 0 -14 6 -14 14 c0 10 14 22 14 22 s14 -12 14 -22 c0 -8 -6 -14 -14 -14z" fill="#EF4444"/>
  <circle cx="372" cy="236" r="5" fill="#fff"/>
  <!-- labels -->
  <text x="112" y="20" class="art-lbl" text-anchor="middle">{escape(lbl_rain)}</text>
  <text x="372" y="110" class="art-lbl" text-anchor="middle">{escape(lbl_clear)}</text>
  <text x="300" y="214" class="art-lbl small" text-anchor="middle">{escape(lbl_flow)}</text>
</svg>"""


ICONS = {
    "pin": '<path d="M24 6c-7.7 0-14 6.1-14 13.7C10 30 24 42 24 42s14-12 14-22.3C38 12.1 31.7 6 24 6z" fill="none" stroke="currentColor" stroke-width="3"/><circle cx="24" cy="20" r="5" fill="currentColor"/>',
    "shield": '<path d="M24 5l15 6v11c0 10-6.5 17-15 21-8.5-4-15-11-15-21V11z" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/><path d="M17 24l5 5 9-10" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
    "eoc": '<rect x="7" y="10" width="34" height="23" rx="3" fill="none" stroke="currentColor" stroke-width="3"/><path d="M18 40h12M24 33v7" stroke="currentColor" stroke-width="3" stroke-linecap="round"/><path d="M12 25l6-6 5 4 6-8 7 6" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
    "map": '<path d="M6 12l11-4 14 5 11-4v28l-11 4-14-5-11 4z" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/><path d="M17 8v29M31 13v29" stroke="currentColor" stroke-width="3"/>',
    "data": '<ellipse cx="24" cy="11" rx="14" ry="5" fill="none" stroke="currentColor" stroke-width="3"/><path d="M10 11v13c0 2.8 6.3 5 14 5s14-2.2 14-5V11M10 24v13c0 2.8 6.3 5 14 5s14-2.2 14-5V24" fill="none" stroke="currentColor" stroke-width="3"/>',
    "gauge": '<path d="M8 32a16 16 0 1 1 32 0" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/><path d="M24 32l8-10" stroke="currentColor" stroke-width="3" stroke-linecap="round"/><circle cx="24" cy="32" r="3" fill="currentColor"/>',
    "person": '<circle cx="24" cy="14" r="7" fill="none" stroke="currentColor" stroke-width="3"/><path d="M10 42c1-9 6.5-14 14-14s13 5 14 14" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>',
}


def icon(name: str, size: int = 44) -> str:
    return f'<svg class="ico" width="{size}" height="{size}" viewBox="0 0 48 48" aria-hidden="true">{ICONS[name]}</svg>'