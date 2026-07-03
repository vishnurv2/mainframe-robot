*** Settings ***
Documentation    Real TN3270 LOGON screen scenarios against the VBank mock host
...              (mock_server/fnb_mock_tn3270.py), driven via the standard
...              robotframework-mainframe3270 library.
Resource         ../resources/tn3270_common.resource
Test Setup       Connect To VBank Mainframe
Test Teardown    Disconnect From VBank Mainframe

*** Test Cases ***
Valid User Can Log On
    Logon To VBank    ${MAINFRAME_USER}    ${MAINFRAME_PASS}
    Page Should Contain String    VBANK MAIN MENU

Invalid Credentials Are Rejected
    Logon To VBank    ${MAINFRAME_USER}    WRONGPASS
    Page Should Contain String    INVALID USERID OR PASSWORD
    Page Should Not Contain String    VBANK MAIN MENU

Invalid Menu Option Shows Error
    Logon To VBank    ${MAINFRAME_USER}    ${MAINFRAME_PASS}
    Select Menu Option    9
    Page Should Contain String    INVALID OPTION SELECTED
