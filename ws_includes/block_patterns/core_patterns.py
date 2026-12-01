"""
Workshop Core Block Patterns (`ws_includes/block_patterns/core_patterns.py`).
Python equivalent of `wp-includes/block-patterns/*.php`.
"""

CORE_PATTERNS = {
    "workshop/hero-banner": {
        "title": "Workshop Hero Banner",
        "categories": ["featured", "banner"],
        "content": '<!-- wp:group --><div class="ws-block-group"><h2>Built with Workshop CMS</h2><p>Fast, open-source Python publishing.</p></div><!-- /wp:group -->',
    },
    "workshop/two-columns-feature": {
        "title": "Two Columns Feature",
        "categories": ["featured", "text"],
        "content": '<!-- wp:columns --><div class="ws-block-columns"><div class="ws-block-column"><h3>Themes</h3><p>Block &amp; Classic PHP themes.</p></div><div class="ws-block-column"><h3>Plugins</h3><p>Python &amp; WordPress hooks.</p></div></div><!-- /wp:columns -->',
    },
}
