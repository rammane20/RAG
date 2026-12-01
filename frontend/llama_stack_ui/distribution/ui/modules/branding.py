# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the terms described in the LICENSE file in
# the root directory of this source tree.

"""
Central branding for the RAG chatbot UI — minimalist look.

Design language: white canvas, hairline borders, near-black accent,
typographic surfaces (no gradients, no icon clutter, generous whitespace).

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

# Brand palette — minimalist monochrome.
# Keep in sync with frontend/.streamlit/config.toml.
PRIMARY_COLOR = "#18181B"   # near-black accent (buttons, links, sliders)
TEXT_COLOR = "#18181B"      # primary text
MUTED_COLOR = "#71717A"     # secondary text
FAINT_COLOR = "#A1A1AA"     # tertiary / footer text
BORDER_COLOR = "#E4E4E7"    # hairline borders and dividers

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
# Global minimal chrome (applied once from app.py)
# ---------------------------------------------------------------------------
_MINIMAL_CSS = f"""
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
    /* Neutral monochrome chat avatars */
    [data-testid^="stChatMessageAvatar"] {{
        filter: grayscale(1);
        opacity: 0.85;
    }}
</style>
"""


def inject_minimal_css() -> None:
    """Apply the global minimalist chrome. Call once from app.py."""
    st.markdown(_MINIMAL_CSS, unsafe_allow_html=True)


def _demo_mode() -> bool:
    """Return True when the UI runs in demo mode (stubbed backend)."""
    return os.environ.get("RAG_DEMO_MODE", "").strip().lower() in ("1", "true", "yes", "on")


def render_brand_header() -> None:
    """Render the compact typographic header shown at the top of every page."""
    demo_badge = (
        '&nbsp;<span style="border:1px solid #D4D4D8;color:#52525B;'
        'padding:1px 10px;border-radius:999px;font-size:0.7rem;'
        'letter-spacing:0.02em;">Demo mode · simulated responses</span>'
        if _demo_mode()
        else ""
    )
    st.markdown(
        f"""
        <div style="display:flex;align-items:baseline;gap:0.75rem;flex-wrap:wrap;
                    padding:0.3rem 0 0.9rem 0;border-bottom:1px solid {BORDER_COLOR};">
            <span style="font-size:1.15rem;font-weight:600;letter-spacing:-0.01em;
                         color:{TEXT_COLOR};">{BRAND_NAME}</span>
            <span style="color:{MUTED_COLOR};font-size:0.875rem;">{TAGLINE}</span>
            {demo_badge}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_welcome_screen() -> None:
    """Render the typographic welcome hero shown before the first message."""
    st.markdown(
        f"""
        <div style="padding:2.5rem 0.2rem 1.6rem 0.2rem;">
            <div style="font-size:1.85rem;font-weight:600;letter-spacing:-0.02em;
                        line-height:1.25;color:{TEXT_COLOR};">
                {TAGLINE}
            </div>
            <p style="margin:0.75rem 0 0 0;color:{MUTED_COLOR};font-size:1rem;">
                One chat interface for all of {COMPANY_NAME}'s internal
                knowledge: <span style="color:{TEXT_COLOR};">{DOMAINS}</span>.
            </p>
            <div style="margin-top:1.9rem;display:grid;gap:0.6rem;max-width:46rem;
                        color:{MUTED_COLOR};font-size:0.925rem;line-height:1.5;">
                <div><span style="color:{TEXT_COLOR};font-weight:600;">Ask your
                    documents</span> — pick a Document Collection in the sidebar
                    and query company policies in natural language.</div>
                <div><span style="color:{TEXT_COLOR};font-weight:600;">Choose a
                    mode</span> — Direct RAG feeds retrieved passages to the
                    model; Agent mode lets it call tools (RAG, web search)
                    itself.</div>
                <div><span style="color:{TEXT_COLOR};font-weight:600;">Tune
                    everything</span> — sampling parameters, safety guardrails
                    and the system prompt live in the sidebar.</div>
                <div><span style="color:{TEXT_COLOR};font-weight:600;">Add
                    knowledge</span> — upload new files on the
                    <b>Upload documents</b> page to extend any collection.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_brand_footer() -> None:
    """Render the small footer shown at the bottom of every page."""
    st.markdown(
        f"""
        <div style="margin-top:3rem;padding-top:0.9rem;
                    border-top:1px solid {BORDER_COLOR};
                    color:{FAINT_COLOR};font-size:0.78rem;">
            {FOOTER_TEXT}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand_footer() -> None:
    """Render a small brand caption at the bottom of the chat sidebar."""
    st.markdown(
        f"""
        <div style="margin-top:1.5rem;padding-top:0.85rem;
                    border-top:1px solid {BORDER_COLOR};
                    color:{MUTED_COLOR};font-size:0.8rem;">
            {BRAND_NAME}<br>
            <span style="color:{FAINT_COLOR};font-size:0.72rem;">
                Powered by Llama Stack · OpenShift AI</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
