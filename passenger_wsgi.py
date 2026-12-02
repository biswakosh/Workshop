"""
cPanel Phusion Passenger WSGI Entry Point (`passenger_wsgi.py`).
Used by cPanel "Setup Python App" (CloudLinux / LiteSpeed / Apache Passenger)
when Workshop files are placed inside the application directory or public_html.
"""

import os
import sys

# Ensure application root is at head of sys.path
APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

# Import the PEP 3333 compliant WSGI application callable
from workshop.wsgi import application  # noqa: E402
