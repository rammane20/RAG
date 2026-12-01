# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the terms described in the LICENSE file in
# the root directory of this source tree.
import logging

import streamlit as st

from llama_stack_ui.distribution.ui.modules.branding import (
    BRAND_NAME,
    BRAND_ICON,
    render_brand_footer,
)


def main():
    # Configure logging to show DEBUG messages by default
    logging.basicConfig(
        level=logging.DEBUG,
        format='[%(levelname)s] %(name)s: %(message)s'
    )
    # Branded browser tab title and favicon
    st.set_page_config(
        page_title=f"{BRAND_NAME} — Enterprise RAG Assistant",
        page_icon=BRAND_ICON,
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Define available pages: path and icon
    pages = {
        "Chat": ("page/playground/chat.py", "💬"),
        "Upload Documents": ("page/upload/upload.py", "📄"),
        "Inspect": ("page/distribution/inspect.py", "🔍"),
    }

    # Build navigation items dynamically
    nav_items = [
        st.Page(path, title=name, icon=icon, default=name == "Chat")
        for name, (path, icon) in pages.items()
    ]
    # Render navigation, grouped under the brand name
    pg = st.navigation({BRAND_NAME: nav_items}, expanded=False)
    pg.run()

    # Branded footer on every page
    render_brand_footer()


if __name__ == "__main__":
    main()
