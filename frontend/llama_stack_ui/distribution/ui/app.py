# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the terms described in the LICENSE file in
# the root directory of this source tree.
import logging

import streamlit as st

from llama_stack_ui.distribution.ui.modules.branding import (
    BRAND_NAME,
    inject_minimal_css,
    render_brand_footer,
)


def main():
    # Configure logging to show DEBUG messages by default
    logging.basicConfig(
        level=logging.DEBUG,
        format='[%(levelname)s] %(name)s: %(message)s'
    )
    # Branded browser tab title (minimalist: no emoji favicon)
    st.set_page_config(
        page_title=f"{BRAND_NAME} — Enterprise RAG Assistant",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Global minimalist chrome (hides default Streamlit header, hairline rules)
    inject_minimal_css()

    # Define available pages (minimal navigation: text only, no icons)
    pages = {
        "Chat": "page/playground/chat.py",
        "Upload documents": "page/upload/upload.py",
        "Inspect": "page/distribution/inspect.py",
    }

    # Build navigation items dynamically
    nav_items = [
        st.Page(path, title=name, default=name == "Chat")
        for name, path in pages.items()
    ]
    # Render navigation, grouped under the brand name
    pg = st.navigation({BRAND_NAME: nav_items}, expanded=False)
    pg.run()

    # Branded footer on every page
    render_brand_footer()


if __name__ == "__main__":
    main()
