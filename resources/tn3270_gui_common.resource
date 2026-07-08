*** Settings ***
Documentation    Connection lifecycle and screen-navigation keywords for driving
...              the VBank mock host (mock_server/fnb_mock_tnX3270.py - same
...              protocol as mock_server/fnb_mock_tn3270.py, separate port) with a
...              real, visible x3270 GUI window instead of the headless s3270
...              emulator used by tn3270_common.resource. On HyperExecute this
...              renders on the display the platform already provisions for
...              captureScreenRecordingForScenarios (see hyperexecute.yaml) -
...              no separate Xvfb needed, just the X core fonts x3270 requires.
...              Keywords mirror tn3270_common.resource one-for-one but also call
...              `Take Screenshot` after each screen transition, since visual
...              evidence of the GUI transaction is the point of this track.
Library          Mainframe3270    visible=${True}    timeout=15 seconds    wait_time=0.3 seconds
Resource         tn3270_gui_variables.resource

*** Keywords ***
Connect To VBank Mainframe GUI
    [Documentation]    utf8=${False}: robotframework-mainframe3270 adds -utf8 to the
    ...    x3270 command line by default, and x3270 3.6 (HyperExecute's apt package)
    ...    rejects that flag and exits immediately - so it must be turned off here.
    Open Connection    ${MAINFRAME_HOST}    port=${MAINFRAME_GUI_PORT}    utf8=${False}
    Wait Field Detected
    Take Screenshot    filename_prefix=logon_screen

Disconnect From VBank Mainframe GUI
    Close Connection

Logon To VBank GUI
    [Arguments]    ${userid}    ${password}
    Write Bare In Position    ${userid}    ${LOGON_USERID_ROW}    ${LOGON_USERID_COL}
    Write Bare In Position    ${password}    ${LOGON_PASSWORD_ROW}    ${LOGON_PASSWORD_COL}
    Send Enter
    Wait Field Detected
    Take Screenshot    filename_prefix=after_logon

Connect And Logon To VBank GUI
    Connect To VBank Mainframe GUI
    Logon To VBank GUI    ${MAINFRAME_USER}    ${MAINFRAME_PASS}

Select Menu Option GUI
    [Documentation]    For the "X" (logoff) option use `Logoff From VBank GUI` instead -
    ...    the goodbye screen has no input fields, so waiting for one here would hang.
    [Arguments]    ${option}
    Write Bare In Position    ${option}    ${MENU_OPTION_ROW}    ${MENU_OPTION_COL}
    Send Enter
    Wait Field Detected

Return To Main Menu GUI
    Send PF    3
    Wait Field Detected
    Take Screenshot    filename_prefix=main_menu

Logoff From VBank GUI
    Write Bare In Position    X    ${MENU_OPTION_ROW}    ${MENU_OPTION_COL}
    Send Enter
    Take Screenshot    filename_prefix=logoff

Go To Account Inquiry GUI
    [Arguments]    ${account}
    Select Menu Option GUI    1
    Write Bare In Position    ${account}    ${INQUIRY_ACCOUNT_ROW}    ${INQUIRY_ACCOUNT_COL}
    Send Enter
    Wait Field Detected
    Take Screenshot    filename_prefix=account_inquiry

Perform Funds Transfer GUI
    [Arguments]    ${from_account}    ${to_account}    ${amount}
    Select Menu Option GUI    2
    Write Bare In Position    ${from_account}    ${TRANSFER_FROM_ROW}    ${TRANSFER_FROM_COL}
    Write Bare In Position    ${to_account}    ${TRANSFER_TO_ROW}    ${TRANSFER_TO_COL}
    Write Bare In Position    ${amount}    ${TRANSFER_AMOUNT_ROW}    ${TRANSFER_AMOUNT_COL}
    Send Enter
    Wait Field Detected
    Take Screenshot    filename_prefix=funds_transfer

View Mini Statement GUI
    [Arguments]    ${account}
    Select Menu Option GUI    3
    Write Bare In Position    ${account}    ${STATEMENT_ACCOUNT_ROW}    ${STATEMENT_ACCOUNT_COL}
    Send Enter
    Wait Field Detected
    Take Screenshot    filename_prefix=mini_statement
