*** Settings ***
Documentation    Connection lifecycle and low-level transaction keywords for talking
...              to the FNB mock mainframe (mock_server/fnb_mock_server.py) over a
...              plain TCP socket (see libs/fnb_client.py).
Library          ../libs/fnb_client.py
Resource         variables.resource

*** Keywords ***
Connect To FNB Mainframe
    [Documentation]    Opens the connection and waits for the initial LOGON screen.
    ${screen}=    Open Fnb Connection    ${MOCK_HOST}    ${MOCK_PORT}    ${TELNET_TIMEOUT}
    RETURN    ${screen}

Send FNB Transaction
    [Documentation]    Sends one line "transaction" (e.g. LOGON, INQUIRY, TRANSFER,
    ...    HISTORY, PF7, PF8, PF3, CLEAR) and waits for the next full screen to be
    ...    painted, detected via the SCREEN_MARKER sentinel the mock server appends
    ...    to every response.
    [Arguments]    ${command}
    ${screen}=    Fnb Transaction    ${command}
    RETURN    ${screen}

Logon To FNB
    [Arguments]    ${userid}    ${password}
    ${screen}=    Send FNB Transaction    LOGON ${userid} ${password}
    RETURN    ${screen}

Close All Connections
    [Documentation]    Named to match the suites' existing Test Teardown calls.
    Close Fnb Connection
