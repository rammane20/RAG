# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the terms described in the LICENSE file in
# the root directory of this source tree.

"""
Central branding for the RAG chatbot UI.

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
BRAND_ICON = "🧠"
TAGLINE = "Your enterprise knowledge, one question away."
DOMAINS = "HR · IT · Sales · Procurement"
FOOTER_TEXT = (
    f"{BRAND_ICON} {BRAND_NAME} · Built on Llama Stack + Streamlit · "
    f"{COMPANY_NAME} is a fictional demo company"
)

# Brand palette (kept in sync with frontend/.streamlit/config.toml)
PRIMARY_COLOR = "#4F46E5"

# Greeting used as the first assistant message in a fresh conversation
GREETING_MESSAGE = (
    f"👋 Hello! I'm **{BRAND_NAME}**, your {COMPANY_NAME} enterprise knowledge "
    "assistant. Ask me about HR policies, IT support, sales and procurement "
    "documents — or upload your own files on the **Upload Documents** page."
)

# Improved default system prompt shown in the sidebar on the chat page
DEFAULT_SYSTEM_PROMPT = (
    f"You are {BRAND_NAME}, a precise enterprise knowledge assistant for "
    f"{COMPANY_NAME}. Answer using the provided company documents when they are "
    "relevant, cite the document you used, and clearly say when something is "
    "not covered by the documents. Keep answers concise and actionable."
)

CHAT_INPUT_PLACEHOLDER = "Ask about HR policies, IT support, sales docs..."


def _demo_mode() -> bool:
    """Return True when the UI runs in demo mode (stubbed backend)."""
    return os.environ.get("RAG_DEMO_MODE", "").strip().lower() in ("1", "true", "yes", "on")


def render_brand_header() -> None:
    """Render the compact branded banner shown at the top of every page."""
    demo_badge = (
        '&nbsp;<span style="background:#FEF3C7;color:#92400E;padding:2px 8px;'
        'border-radius:10px;font-size:0.72em;">🧪 Demo mode — simulated responses</span>'
        if _demo_mode()
        else ""
    )
    st.markdown(
        f"""
        <div style="display:flex;align-items:baseline;gap:0.6rem;flex-wrap:wrap;
                    padding:0.35rem 0 0.55rem 0;border-bottom:2px solid {PRIMARY_COLOR}33;">
            <span style="font-size:1.5rem;">{BRAND_ICON}</span>
            <span style="font-size:1.35rem;font-weight:700;color:{PRIMARY_COLOR};">
                {BRAND_NAME}
            </span>
            <span style="color:#6B7280;font-size:0.9rem;">{TAGLINE}</span>
            {demo_badge}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_welcome_screen() -> None:
    """Render the welcome card shown on the chat page before the first message."""
    st.markdown(
        f"""
        <div style="background:linear-gradient(135deg, {PRIMARY_COLOR}14, {PRIMARY_COLOR}05);
                    border:1px solid {PRIMARY_COLOR}33;border-radius:14px;
                    padding:1.5rem 1.75rem;">
            <h3 style="margin:0 0 0.4rem 0;">👋 Welcome to {BRAND_NAME}</h3>
            <p style="margin:0 0 0.8rem 0;color:#374151;">
                One chat interface for all of {COMPANY_NAME}'s internal knowledge:
                <b>{DOMAINS}</b>.
            </p>
            <ul style="margin:0;padding-left:1.2rem;color:#374151;">
                <li>📄 <b>Ask your documents</b> — pick a Document Collection in the
                    sidebar and query company policies in natural language.</li>
                <li>🤖 <b>Choose a mode</b> — Direct RAG feeds retrieved passages to the
                    model; Agent-based mode lets it call tools (RAG, web search) itself.</li>
                <li>⚙️ <b>Tune everything</b> — sampling parameters, safety guardrails
                    and the system prompt live in the sidebar.</li>
                <li>⬆️ <b>Add knowledge</b> — upload new files on the
                    <b>Upload Documents</b> page to extend any collection.</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_brand_footer() -> None:
    """Render the small footer shown at the bottom of every page."""
    st.markdown(
        f"""
        <div style="margin-top:2.5rem;padding-top:0.6rem;
                    border-top:1px solid #E5E7EB;color:#9CA3AF;font-size:0.8rem;
                    text-align:center;">
            {FOOTER_TEXT}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand_footer() -> None:
    """Render a small brand caption at the bottom of the chat sidebar."""
    st.markdown(
        f"""
        <div style="margin-top:1.2rem;color:#9CA3AF;font-size:0.78rem;">
            {BRAND_ICON} {BRAND_NAME}<br>
            <span style="font-size:0.72rem;">Powered by Llama Stack · OpenShift AI</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
