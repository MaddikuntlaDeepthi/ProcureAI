
"""
ProcureAI - Secure AI Response Renderer.

Supports restricted Markdown formatting for untrusted
AI-generated responses.
"""

import re
import unicodedata

import streamlit as st


RENDERER_VERSION = "1.0.0"

MAX_RESPONSE_LENGTH = 50_000

DEFAULT_RESPONSE = "No response text was returned."


# =========================================================
# 1. SECURITY PATTERNS
# =========================================================

UNSAFE_MARKDOWN_PATTERN = re.compile(
    r"""[<>\[\]\\&:@$]|"""
    r"""(?:https?|ftp|file|data|javascript|mailto)\s*:|"""
    r"""www\.|"""
    r"""^\s*```|"""
    r"""^\s*~~~""",
    flags=re.IGNORECASE | re.MULTILINE,
)


# =========================================================
# 2. CONTENT VALIDATION
# =========================================================

def normalize_response(
    content: object,
) -> str:

    if not isinstance(content, str):
        return DEFAULT_RESPONSE

    content = unicodedata.normalize(
        "NFKC",
        content,
    )

    content = content.replace(
        "\r\n",
        "\n",
    ).replace(
        "\r",
        "\n",
    )

    content = "".join(
        character
        for character in content
        if character in ("\n", "\t")
        or not unicodedata.category(
            character
        ).startswith("C")
    )

    content = content.strip()

    if not content:
        return DEFAULT_RESPONSE

    if len(content) > MAX_RESPONSE_LENGTH:

        content = (
            content[:MAX_RESPONSE_LENGTH]
            + "\n\n[Response truncated]"
        )

    return content


# =========================================================
# 3. RESTRICTED MARKDOWN PREPARATION
# =========================================================

def prepare_safe_markdown(
    content: object,
) -> str:

    text = normalize_response(content)

    # Convert common HTML line breaks to plain
    # separators, without rendering HTML.

    text = re.sub(
        r"<br\s*/?>",
        " ; ",
        text,
        flags=re.IGNORECASE,
    )

    # Replace potentially active Markdown characters
    # with visually similar non-syntax characters.

    replacements = str.maketrans({
        "<": "＜",
        ">": "＞",
        "[": "［",
        "]": "］",
        "\\": "＼",
        "&": "＆",
        "@": "＠",
        ":": "：",
        "$": "＄",
    })

    text = text.translate(replacements)

    # Disable automatic URL and domain rendering.

    text = re.sub(
        r"(?i)\bwww\.",
        "www．",
        text,
    )

    # Disable fenced code blocks.

    text = text.replace("```", "｀｀｀")
    text = text.replace("~~~", "～～～")

    return text


# =========================================================
# 4. SAFETY CHECK
# =========================================================

def is_safe_markdown(
    content: object,
) -> bool:

    if not isinstance(content, str):
        return False

    if len(content) > MAX_RESPONSE_LENGTH + 100:
        return False

    return (
        UNSAFE_MARKDOWN_PATTERN.search(content)
        is None
    )


# =========================================================
# 5. STREAMLIT RESPONSE RENDERER
# =========================================================

def render_ai_response(
    content: object,
) -> None:

    safe_content = prepare_safe_markdown(
        content
    )

    if not is_safe_markdown(safe_content):

        st.text(
            normalize_response(content)
        )

        return

    st.markdown(
        safe_content,
        unsafe_allow_html=False,
    )
