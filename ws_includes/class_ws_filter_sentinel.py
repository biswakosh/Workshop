"""
Workshop Filter Sentinel (`ws_includes/class_ws_filter_sentinel.py`).
Python equivalent of `wp-includes/class-wp-filter-sentinel.php`.
"""


class WS_Filter_Sentinel:
    """Sentinel class indicating a hook iteration was short-circuited or emptied."""
    pass


WP_Filter_Sentinel = WS_Filter_Sentinel
