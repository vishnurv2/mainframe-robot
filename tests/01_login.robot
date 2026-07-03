*** Settings ***
Documentation    Logon screen scenarios for the FNB mainframe mock.
Resource         ../resources/common.resource
Resource         ../resources/variables.resource
Test Setup       Connect To FNB Mainframe
Test Teardown    Close All Connections

*** Test Cases ***
Valid User Can Log On
    [Documentation]    A user with correct credentials reaches the main menu.
    ${screen}=    Logon To FNB    ${VALID_USER}    ${VALID_PASSWORD}
    Should Contain    ${screen}    MAIN MENU
    Should Contain    ${screen}    WELCOME  ${VALID_USER}

Invalid Password Is Rejected
    [Documentation]    A wrong password keeps the user on the logon screen with an error.
    ${screen}=    Logon To FNB    ${VALID_USER}    WrongPass1
    Should Contain    ${screen}    INVALID PASSWORD
    Should Not Contain    ${screen}    MAIN MENU

Unknown Userid Is Rejected
    ${screen}=    Logon To FNB    NOSUCHUSR    Whatever1
    Should Contain    ${screen}    USERID NOT FOUND

Locked Userid Cannot Log On
    ${screen}=    Logon To FNB    ${LOCKED_USER}    ${LOCKED_PASSWORD}
    Should Contain    ${screen}    USERID LOCKED

Account Locks After Repeated Bad Passwords
    [Documentation]    Three consecutive bad passwords lock the account, mirroring
    ...    real mainframe RACF/ACF2 lockout policy. Runs against OTHER_USER so it
    ...    does not affect the other logon tests in this suite.
    Send FNB Transaction    LOGON ${OTHER_USER} badpass1
    Send FNB Transaction    LOGON ${OTHER_USER} badpass2
    ${screen}=    Send FNB Transaction    LOGON ${OTHER_USER} badpass3
    Should Contain    ${screen}    USERID LOCKED
