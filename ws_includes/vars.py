"""
Workshop Environment & Browser Detection Variables (`ws_includes/vars.py`).
Python equivalent of `wp-includes/vars.php`.
"""

import sys

is_win32 = sys.platform.startswith("win")
is_linux = sys.platform.startswith("linux")
is_mac = sys.platform == "darwin"
is_chrome = False
is_gecko = False
is_safari = False
is_edge = False
is_apache = False
is_nginx = False
is_iis7 = False
pagenow = "index.py"
