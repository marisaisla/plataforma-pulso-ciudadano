"""Browser metadata for the Spanish Streamlit interface."""
import streamlit as st


# Browser translators can replace React-owned text nodes, causing removeChild
# errors on the next rerun. Only set document metadata; never patch DOM methods
# or try to remove translator-created nodes from an already translated page.
_BROWSER_METADATA = """
<script>
(() => {
    const root = document.documentElement;
    root.setAttribute('lang', 'es-MX');
    root.setAttribute('translate', 'no');
    root.classList.add('notranslate');
    let meta = document.head.querySelector('meta[name="google"]');
    if (!meta) {
        meta = document.createElement('meta');
        meta.setAttribute('name', 'google');
        document.head.appendChild(meta);
    }
    meta.setAttribute('content', 'notranslate');
})();
</script>
"""


def configure_browser_ui():
    """Run before login and every route, including questionnaire capture.

    A previously translated tab still needs a full reload to restore React's
    original DOM. This constant script contains no user or document content.
    """
    st.html(_BROWSER_METADATA, unsafe_allow_javascript=True)
