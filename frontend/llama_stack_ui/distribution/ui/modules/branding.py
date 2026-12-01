# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the terms described in the LICENSE file in
# the root directory of this source tree.

"""
Central branding for the RAG chatbot UI — minimal landing-page look.

Design language (inspired by clean minimal landing-page layouts like the
Nexcent-style agency templates): white canvas, a soft #F5F7FA hero band,
one green accent (#4CAF4F), near-black headings (#18191F), gray body text,
hairline borders, rounded cards and a dark #263238 footer strip.
No gradients, no icon clutter, generous whitespace.

Change the brand here once and every page (chat, upload, inspect, browser
tab title, welcome screen, footer) picks it up automatically.
"""

import os

import streamlit as st

# ---------------------------------------------------------------------------
# Brand constants — edit these to rebrand the assistant
# ---------------------------------------------------------------------------
BRAND_NAME = "FantaCo Assist"
COMPANY_NAME = "FantaCo"
TAGLINE = "Your enterprise knowledge, one question away."
DOMAINS = "HR · IT · Sales · Procurement"
FOOTER_TEXT = (
    f"{BRAND_NAME} — built on Llama Stack and Streamlit. "
    f"{COMPANY_NAME} is a fictional demo company."
)

# Brand palette — minimal landing-page look (Nexcent-style tokens).
# Keep in sync with frontend/.streamlit/config.toml.
ACCENT_COLOR = "#4CAF4F"      # green accent (buttons, highlights, links)
ACCENT_HOVER = "#3E9142"      # slightly darker green for text on white
HEADING_COLOR = "#18191F"     # near-black headings and strong text
TEXT_COLOR = "#18191F"        # primary text
BODY_COLOR = "#4D4D4D"        # body copy
MUTED_COLOR = "#717171"       # secondary text
FAINT_COLOR = "#8D8D8D"       # tertiary / footer text
BORDER_COLOR = "#E5E7EB"      # hairline borders and dividers
HERO_BG = "#F5F7FA"           # soft hero / section band
DARK_BG = "#263238"           # dark footer strip
WHITE = "#FFFFFF"

# Greeting used as the first assistant message in a fresh conversation
GREETING_MESSAGE = (
    f"Hello — I'm **{BRAND_NAME}**, your {COMPANY_NAME} enterprise knowledge "
    "assistant. Ask me about HR policies, IT support, sales and procurement "
    "documents, or upload your own files on the **Upload documents** page."
)

# Improved default system prompt shown in the sidebar on the chat page
DEFAULT_SYSTEM_PROMPT = (
    f"You are {BRAND_NAME}, a precise enterprise knowledge assistant for "
    f"{COMPANY_NAME}. Answer using the provided company documents when they are "
    "relevant, cite the document you used, and clearly say when something is "
    "not covered by the documents. Keep answers concise and actionable."
)

CHAT_INPUT_PLACEHOLDER = "Ask about HR policies, IT support, sales docs..."

# ---------------------------------------------------------------------------
# Global chrome (applied once from app.py)
# ---------------------------------------------------------------------------
_GLOBAL_CSS = f"""
<style>
    /* Hide Streamlit's default top bar for a clean canvas */
    [data-testid="stHeader"] {{ display: none; }}
    [data-testid="stAppFooter"] {{ display: none; }}
    /* Tighten the top of the content column */
    .block-container {{ padding-top: 1.25rem; }}
    /* Hairline horizontal rules instead of heavy dividers */
    hr {{ border: none; border-top: 1px solid {BORDER_COLOR}; margin: 1.1rem 0; }}
    /* Quiet expander headers */
    [data-testid="stExpander"] summary {{
        font-size: 0.875rem; color: {MUTED_COLOR};
    }}
    /* Green primary buttons with the soft landing-page hover glow */
    [data-testid="stBaseButton-primary"] {{
        border-radius: 6px;
        font-weight: 600;
    }}
    [data-testid="stBaseButton-primary"]:hover {{
        box-shadow: 0 0 18px rgba(76, 175, 79, 0.40);
    }}
    /* Neutral monochrome chat avatars */
    [data-testid^="stChatMessageAvatar"] {{
        filter: grayscale(1);
        opacity: 0.85;
    }}
    /* Green focus ring on the chat input */
    [data-testid="stChatInput"] textarea:focus {{
        border-color: {ACCENT_COLOR} !important;
        box-shadow: 0 0 0 1px {ACCENT_COLOR}22 !important;
    }}
</style>
"""


def inject_minimal_css() -> None:
    """Apply the global minimal chrome. Call once from app.py."""
    st.markdown(_GLOBAL_CSS, unsafe_allow_html=True)


def _demo_mode() -> bool:
    """Return True when the UI runs in demo mode (stubbed backend)."""
    return os.environ.get("RAG_DEMO_MODE", "").strip().lower() in ("1", "true", "yes", "on")


def render_brand_header() -> None:
    """Render the compact landing-page header shown at the top of every page."""
    demo_badge = (
        '&nbsp;<span style="border:1px solid {b};color:{c};background:{bg};'
        'padding:3px 12px;border-radius:999px;font-size:0.72rem;'
        'letter-spacing:0.02em;">Demo mode · simulated responses</span>'
    ).format(
        b="#BFDFC1",
        c=ACCENT_HOVER,
        bg="#F1F8F1",
    ) if _demo_mode() else ""
    st.markdown(
        '<div style="display:flex;align-items:center;gap:0.75rem;flex-wrap:wrap;'
        'padding:0.35rem 0 1rem 0;border-bottom:1px solid ' + BORDER_COLOR + ';">'
        '<span style="display:inline-flex;align-items:center;gap:0.55rem;">'
        '<span style="width:22px;height:22px;border-radius:6px;background:'
        + ACCENT_COLOR + ';display:inline-block;"></span>'
        '<span style="font-size:1.15rem;font-weight:700;letter-spacing:-0.01em;'
        'color:' + HEADING_COLOR + ';">' + BRAND_NAME + '</span></span>'
        '<span style="color:' + MUTED_COLOR + ';font-size:0.875rem;">'
        + TAGLINE + '</span>' + demo_badge + '</div>',
        unsafe_allow_html=True,
    )


def render_welcome_screen() -> None:
    """Render the landing-page hero shown before the first message."""
    cards = [
        ("Ask your documents",
         "Pick a Document Collection in the sidebar and query company "
         "policies in natural language."),
        ("Choose a mode",
         "Direct RAG feeds retrieved passages to the model; Agent mode lets "
         "it call tools (RAG, web search) itself."),
        ("Tune everything",
         "Sampling parameters, safety guardrails and the system prompt live "
         "in the sidebar."),
        ("Add knowledge",
         "Upload new files on the Upload documents page to extend any "
         "collection."),
    ]
    card_html = "".join(
        '<div style="background:' + WHITE + ';border:1px solid ' + BORDER_COLOR
        + ';border-radius:10px;padding:0.95rem 1.1rem;">'
        '<div style="display:flex;align-items:center;gap:0.5rem;">'
        '<span style="width:9px;height:9px;border-radius:3px;background:'
        + ACCENT_COLOR + ';display:inline-block;"></span>'
        '<span style="color:' + HEADING_COLOR + ';font-weight:600;'
        'font-size:0.925rem;">' + title + '</span></div>'
        '<div style="margin-top:0.4rem;color:' + MUTED_COLOR + ';'
        'font-size:0.875rem;line-height:1.5;">' + desc + '</div></div>'
        for title, desc in cards
    )
    st.markdown(
        '<div style="background:' + HERO_BG + ';border-radius:16px;'
        'padding:2.4rem 2.2rem 2.2rem 2.2rem;margin-top:1.1rem;">'
        '<div style="font-size:2rem;font-weight:700;letter-spacing:-0.02em;'
        'line-height:1.3;color:' + HEADING_COLOR + ';">'
        'Your enterprise knowledge,<br>'
        '<span style="color:' + ACCENT_COLOR + ';">one question away.</span></div>'
        '<p style="margin:0.9rem 0 0 0;color:' + MUTED_COLOR + ';font-size:1rem;'
        'line-height:1.55;max-width:44rem;">'
        'One chat interface for all of ' + COMPANY_NAME + "'s internal knowledge: "
        '<span style="color:' + HEADING_COLOR + ';font-weight:600;">'
        + DOMAINS + '</span>.</p>'
        '<div style="margin-top:1.8rem;display:grid;gap:0.75rem;'
        'grid-template-columns:1fr 1fr;max-width:52rem;">'
        + card_html + '</div></div>',
        unsafe_allow_html=True,
    )


def render_brand_footer() -> None:
    """Render the dark footer strip shown at the bottom of every page."""
    st.markdown(
        '<div style="margin-top:3rem;background:' + DARK_BG + ';border-radius:12px;'
        'padding:1rem 1.4rem;display:flex;justify-content:space-between;'
        'align-items:center;flex-wrap:wrap;gap:0.4rem;">'
        '<div style="color:' + WHITE + ';font-size:0.82rem;">'
        '<span style="color:' + ACCENT_COLOR + ';font-weight:700;'
        'font-size:0.9rem;">' + BRAND_NAME + '</span>'
        '<span style="color:#B0BEC5;">&nbsp;&middot;&nbsp;built on Llama Stack and '
        'Streamlit&nbsp;&middot;&nbsp;' + COMPANY_NAME + ' is a fictional demo company.</span></div>'
        '<div style="color:#78909C;font-size:0.75rem;">'
        'Enterprise RAG &middot; HR &middot; IT &middot; Sales &middot; Procurement</div></div>',
        unsafe_allow_html=True,
    )


def render_sidebar_brand_footer() -> None:
    """Render a small brand caption at the bottom of the chat sidebar."""
    st.markdown(
        '<div style="margin-top:1.5rem;padding-top:0.85rem;'
        'border-top:1px solid ' + BORDER_COLOR + ';color:' + MUTED_COLOR
        + ';font-size:0.8rem;">'
        '<span style="display:inline-block;width:8px;height:8px;'
        'border-radius:3px;background:' + ACCENT_COLOR + ';'
        'margin-right:0.4rem;"></span>' + BRAND_NAME + '<br>'
        '<span style="color:' + FAINT_COLOR + ';font-size:0.72rem;">'
        'Powered by Llama Stack &middot; OpenShift AI</span></div>',
        unsafe_allow_html=True,
    )
