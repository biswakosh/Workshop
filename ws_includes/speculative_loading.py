"""
Workshop Speculative Loading API (`ws_includes/speculative_loading.py`).
Python equivalent of `wp-includes/speculative-loading.php`.
"""

from ws_includes.class_ws_speculation_rules import WS_Speculation_Rules


def ws_get_speculation_rules() -> WS_Speculation_Rules:
    rules = WS_Speculation_Rules()
    rules.add_rule("prefetch", "core-default", {"source": "document", "where": {"href_matches": "/*"}, "eagerness": "conservative"})
    return rules


def ws_print_speculation_rules() -> str:
    return f'<script type="speculationrules">{ws_get_speculation_rules().to_json()}</script>'


wp_get_speculation_rules = ws_get_speculation_rules
wp_print_speculation_rules = ws_print_speculation_rules
