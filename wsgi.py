"""Entry point used by PythonAnywhere (or any other WSGI host).

The hosting site looks for a variable named "application".
Your laptop uses app.py instead, and so does Vercel.
DEPLOY.md shows the settings to put in the host's WSGI file.
"""

import os
import sys

PROJECT_HOME = os.path.dirname(os.path.abspath(__file__))
if PROJECT_HOME not in sys.path:
    sys.path.insert(0, PROJECT_HOME)

from app import app as application, require_online_settings

# A public site must not start with the example passwords or without email.
require_online_settings()
