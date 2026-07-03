*** Settings ***
Documentation    Connection lifecycle and screen-navigation keywords for driving
...              the real TN3270 mock host (mock_server/fnb_mock_tn3270.py) through
...              the standard robotframework-mainframe3270 library. visible=${False}
...              runs the headless s3270/ws3270 emulator (no X server needed), which
...              is what HyperExecute's Linux VMs provide after `apt-get install x3270`.
Library          Mainframe3270    visible=${False}    timeout=15 seconds    wait_time=0.3 seconds
Resource         tn3270_variables.resource

*** Keywords ***
Connect To VBank Mainframe
    Open Connection    ${MAINFRAME_HOST}    port=${MAINFRAME_PORT}
    Wait Field Detected

Disconnect From VBank Mainframe
    Close Connection

Logon To VBank
    [Documentation]    Waits for the *next* screen (MENU, or LOGON redrawn with an
    ...    error) to actually be painted before returning, instead of trusting the
    ...    library's fixed wait_time sleep after Send Enter.
    [Arguments]    ${userid}    ${password}
    Write Bare In Position    ${userid}    ${LOGON_USERID_ROW}    ${LOGON_USERID_COL}
    Write Bare In Position    ${password}    ${LOGON_PASSWORD_ROW}    ${LOGON_PASSWORD_COL}
    Send Enter
    Wait Field Detected

Connect And Logon To VBank
    Connect To VBank Mainframe
    Logon To VBank    ${MAINFRAME_USER}    ${MAINFRAME_PASS}

Select Menu Option
    [Documentation]    For the "X" (logoff) option use `Logoff From VBank` instead -
    ...    the goodbye screen has no input fields, so waiting for one here would hang.
    [Arguments]    ${option}
    Write Bare In Position    ${option}    ${MENU_OPTION_ROW}    ${MENU_OPTION_COL}
    Send Enter
    Wait Field Detected

Return To Main Menu
    Send PF    3
    Wait Field Detected

Logoff From VBank
    Write Bare In Position    X    ${MENU_OPTION_ROW}    ${MENU_OPTION_COL}
    Send Enter

Go To Account Inquiry
    [Arguments]    ${account}
    Select Menu Option    1
    Write Bare In Position    ${account}    ${INQUIRY_ACCOUNT_ROW}    ${INQUIRY_ACCOUNT_COL}
    Send Enter
    Wait Field Detected

Perform Funds Transfer
    [Arguments]    ${from_account}    ${to_account}    ${amount}
    Select Menu Option    2
    Write Bare In Position    ${from_account}    ${TRANSFER_FROM_ROW}    ${TRANSFER_FROM_COL}
    Write Bare In Position    ${to_account}    ${TRANSFER_TO_ROW}    ${TRANSFER_TO_COL}
    Write Bare In Position    ${amount}    ${TRANSFER_AMOUNT_ROW}    ${TRANSFER_AMOUNT_COL}
    Send Enter
    Wait Field Detected

View Mini Statement
    [Arguments]    ${account}
    Select Menu Option    3
    Write Bare In Position    ${account}    ${STATEMENT_ACCOUNT_ROW}    ${STATEMENT_ACCOUNT_COL}
    Send Enter
    Wait Field Detected
