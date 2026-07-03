*** Settings ***
Documentation    Connection details and screen field coordinates for the real
...              TN3270 mock host (mock_server/fnb_mock_tn3270.py), driven via the
...              robotframework-mainframe3270 library. Coordinates are 1-based
...              (ypos/xpos), matching the library's convention, derived from the
...              0-based (row, col) positions used when the mock builds each screen.

*** Variables ***
${MAINFRAME_HOST}          %{MAINFRAME_HOST=127.0.0.1}
${MAINFRAME_PORT}          %{MAINFRAME_PORT=3270}
${MAINFRAME_USER}          %{MAINFRAME_USER=MOCKUSER}
${MAINFRAME_PASS}          %{MAINFRAME_PASS=MOCKPASS}

${VALID_ACCOUNT_1}         1001
${VALID_ACCOUNT_2}         1002
${VALID_ACCOUNT_3}         1003

# LOGON screen
${LOGON_USERID_ROW}        8
${LOGON_USERID_COL}        26
${LOGON_PASSWORD_ROW}      10
${LOGON_PASSWORD_COL}      26

# MAIN MENU screen
${MENU_OPTION_ROW}         12
${MENU_OPTION_COL}         21

# ACCOUNT BALANCE INQUIRY screen
${INQUIRY_ACCOUNT_ROW}     4
${INQUIRY_ACCOUNT_COL}     28

# FUNDS TRANSFER screen
${TRANSFER_FROM_ROW}       4
${TRANSFER_FROM_COL}       26
${TRANSFER_TO_ROW}         6
${TRANSFER_TO_COL}         26
${TRANSFER_AMOUNT_ROW}     8
${TRANSFER_AMOUNT_COL}     26

# MINI STATEMENT screen
${STATEMENT_ACCOUNT_ROW}   4
${STATEMENT_ACCOUNT_COL}   28
