*** Settings ***
Documentation    Connection details for the GUI-mode x3270 track. Reuses the
...              host/credentials/screen-field coordinates from
...              tn3270_variables.resource (same mock protocol, same screens) and
...              adds only what's different: a separate port so
...              mock_server/fnb_mock_tnX3270.py can run alongside the headless
...              mock on port 3270.
Resource         tn3270_variables.resource

*** Variables ***
${MAINFRAME_GUI_PORT}      %{MAINFRAME_GUI_PORT=3272}
