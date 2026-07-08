#!/usr/bin/env python3
"""
Entry point for the GUI-mode TN3270 track.

The wire protocol is identical to fnb_mock_tn3270.py (see that module for the
actual Telnet negotiation + 3270 data-stream implementation) - a real x3270
GUI client and the headless s3270 client speak the exact same bytes. What
differs is the Robot Framework side (``visible=${True}`` in
resources/tn3270_gui_common.resource, which makes robotframework-mainframe3270
launch ``x3270`` instead of ``s3270``), and x3270 needs a real or virtual
(Xvfb) X display to even start.

This listens on its own port (default 3272, ``MAINFRAME_GUI_PORT``) so the
GUI suite can run at the same time as the headless suite against
fnb_mock_tn3270.py on port 3270, without the two fighting over one socket.
"""

import os

from fnb_mock_tn3270 import run_mock_server

if __name__ == "__main__":
    run_mock_server(port=int(os.environ.get("MAINFRAME_GUI_PORT", "3272")))
