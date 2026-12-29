"""Kunstnervennlig tema for Galleri Uthuset (Streamlit)."""

from __future__ import annotations

import streamlit as st


def apply_base_theme_css(*, has_custom_background: bool = False) -> None:
    """Typografi, atmosfære og roligere Streamlit-chrome."""
    # Bakgrunn: subtil oliven/blekk-gradient når ingen bildebakgrunn er satt.
    # Unngår flat single-color, purple-klisjé og cream/terracotta-klisjé.
    atmosphere = ""
    if not has_custom_background:
        atmosphere = """
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(1200px 600px at 12% -10%, rgba(184, 140, 74, 0.18), transparent 55%),
    radial-gradient(900px 500px at 95% 15%, rgba(47, 111, 94, 0.22), transparent 50%),
    linear-gradient(165deg, #141816 0%, #1c2420 48%, #121614 100%);
  background-attachment: fixed;
}
"""

    st.markdown(
        f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap');

html, body, [class*="css"]  {{
  font-family: "Source Serif 4", Georgia, "Times New Roman", serif !important;
}}

h1, h2, h3, .gu-brand, [data-testid="stMarkdownContainer"] h1 {{
  font-family: Fraunces, Georgia, serif !important;
  letter-spacing: -0.02em;
  font-weight: 700 !important;
}}

{atmosphere}

[data-testid="stHeader"] {{
  background: rgba(20, 24, 22, 0.55);
  backdrop-filter: blur(8px);
}}

section.main > div {{
  padding-top: 0.6rem;
}}

.gu-brand {{
  font-size: clamp(2.4rem, 6vw, 3.6rem);
  line-height: 1.05;
  margin: 0.2rem 0 0.35rem 0;
  color: #f3efe6;
}}

.gu-brand-mark {{
  display: inline-block;
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 999px;
  background: #c4a35a;
  margin-right: 0.55rem;
  vertical-align: middle;
  transform: translateY(-0.18em);
  animation: gu-pulse-soft 3.2s ease-in-out infinite;
}}

.gu-lede {{
  font-size: 1.12rem;
  color: rgba(243, 239, 230, 0.82);
  max-width: 36rem;
  margin: 0 0 1.1rem 0;
}}

.gu-hero {{
  padding: 1.1rem 0 0.4rem 0;
  margin-bottom: 0.6rem;
  border-bottom: 1px solid rgba(243, 239, 230, 0.12);
  animation: gu-fade-up 0.7s ease-out both;
}}

@keyframes gu-fade-up {{
  from {{ opacity: 0; transform: translateY(10px); }}
  to {{ opacity: 1; transform: translateY(0); }}
}}

@keyframes gu-pulse-soft {{
  0%, 100% {{ opacity: 0.75; transform: translateY(-0.18em) scale(1); }}
  50% {{ opacity: 1; transform: translateY(-0.18em) scale(1.08); }}
}}

.gu-section-label {{
  text-transform: uppercase;
  letter-spacing: 0.14em;
  font-size: 0.72rem;
  color: rgba(196, 163, 90, 0.95);
  font-family: Fraunces, Georgia, serif !important;
  margin-bottom: 0.35rem;
}}

.gu-series-title {{
  font-family: Fraunces, Georgia, serif !important;
  font-size: 1.35rem;
  color: #f3efe6;
  margin: 1.15rem 0 0.55rem 0;
  padding-bottom: 0.3rem;
  border-bottom: 1px solid rgba(196, 163, 90, 0.35);
}}

.gu-series-count {{
  margin-left: 0.55rem;
  font-size: 0.82rem;
  color: rgba(243, 239, 230, 0.62);
  font-family: "Source Serif 4", Georgia, serif !important;
}}

.gu-work-meta {{
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  margin: 0.35rem 0 0.15rem 0;
}}

.gu-work-status,
.gu-series-pill {{
  display: inline-block;
  border-radius: 999px;
  padding: 0.12rem 0.6rem;
  font-size: 0.78rem;
  letter-spacing: 0.02em;
}}

.gu-work-status {{
  background: rgba(47, 111, 94, 0.35);
  border: 1px solid rgba(143, 188, 168, 0.45);
  color: #e7f2ec;
}}

.gu-series-pill {{
  background: rgba(196, 163, 90, 0.16);
  border: 1px solid rgba(196, 163, 90, 0.4);
  color: #f3efe6;
}}

.gu-login-or {{
  text-align: center;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  font-size: 0.78rem;
  color: rgba(196, 163, 90, 0.95);
  margin: 1.1rem 0 0.85rem 0;
}}

.gu-chip-row {{
  margin: 0.2rem 0 0.35rem 0;
}}

.gu-chip {{
  display: inline-block;
  margin: 0.1rem 0.28rem 0.1rem 0;
  padding: 0.1rem 0.55rem;
  border-radius: 999px;
  background: rgba(243, 239, 230, 0.08);
  border: 1px solid rgba(243, 239, 230, 0.16);
  color: rgba(243, 239, 230, 0.9);
  font-size: 0.8rem;
}}

.gu-history-item {{
  padding: 0.4rem 0;
  border-bottom: 1px solid rgba(243, 239, 230, 0.1);
  color: rgba(243, 239, 230, 0.9);
}}

.gu-register-card {{
  background: rgba(37, 43, 39, 0.62);
  border: 1px solid rgba(196, 163, 90, 0.28);
  border-radius: 16px;
  padding: 1rem 1.1rem 0.4rem 1.1rem;
  margin: 0.4rem 0 1rem 0;
}}

.gu-register-card p {{
  color: rgba(243, 239, 230, 0.86);
  margin: 0 0 0.7rem 0;
}}

div[data-testid="stRadio"] > label {{
  display: none;
}}

div[data-testid="stRadio"] div[role="radiogroup"] {{
  gap: 0.35rem;
  flex-wrap: wrap;
}}

div[data-testid="stRadio"] label[data-baseweb="radio"] {{
  background: rgba(37, 43, 39, 0.72);
  border: 1px solid rgba(243, 239, 230, 0.12);
  border-radius: 999px;
  padding: 0.35rem 0.9rem;
  transition: border-color 0.2s ease, background 0.2s ease;
}}

div[data-testid="stExpander"] {{
  background: rgba(37, 43, 39, 0.55);
  border: 1px solid rgba(243, 239, 230, 0.1);
  border-radius: 12px;
}}

@media (max-width: 640px) {{
  .gu-brand {{
    font-size: 2.15rem;
  }}
  .gu-lede {{
    font-size: 1.02rem;
  }}
}}
</style>
        """,
        unsafe_allow_html=True,
    )


def render_brand_hero(*, lede: str, show_mark: bool = True) -> None:
    mark = '<span class="gu-brand-mark"></span>' if show_mark else ""
    st.markdown(
        f"""
<div class="gu-hero">
  <div class="gu-section-label">Galleri</div>
  <div class="gu-brand">{mark}Galleri Uthuset</div>
  <p class="gu-lede">{lede}</p>
</div>
        """,
        unsafe_allow_html=True,
    )
