"""Entry point used by PythonAnywhere (or any other WSGI host).

The hosting site looks for a variable named "application".
Your laptop uses app.py instead, so you can ignore this file until you deploy.
DEPLOY.md shows the settings to put in the host's WSGI file.
"""

import os
import sys

PROJECT_HOME = os.path.dirname(os.path.abspath(__file__))
if PROJECT_HOME not in sys.path:
    sys.path.insert(0, PROJECT_HOME)

import config
import mailer

# A public site with the starting passwords would let anyone open the
# dashboard or forge logins, so refuse to start until they are changed.
if config.SECRET_KEY == "dev-only-change-me" or config.ADMIN_PASSWORD == "study-admin":
    raise RuntimeError("Set SECRET_KEY and ADMIN_PASSWORD before putting FocusList online. See DEPLOY.md.")

# Without a mail server nobody could sign up with an email code.
if not mailer.is_configured():
    raise RuntimeError("Set MAIL_SERVER, MAIL_USERNAME, and MAIL_PASSWORD so sign-up codes can be emailed. See DEPLOY.md.")

from app import app as application
