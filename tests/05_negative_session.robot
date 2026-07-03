*** Settings ***
Documentation    Session-level negative scenarios: unauthenticated access, timeouts,
...              unrecognized transaction codes, and clean logoff.
Resource         ../resources/fnb_screens.resource
Resource         ../resources/variables.resource
Test Setup       Connect To FNB Mainframe
Test Teardown    Close All Connections

*** Test Cases ***
Transaction Before Logon Is Rejected
    ${screen}=    Go To Account Inquiry    ${VALID_ACCOUNT_1}
    Should Contain    ${screen}    PLEASE LOGON FIRST

Unrecognized Transaction Code Shows Error
    Logon To FNB    ${VALID_USER}    ${VALID_PASSWORD}
    ${screen}=    Send FNB Transaction    BOGUSTX
    Should Contain    ${screen}    INVALID PF KEY / TRANSACTION CODE

Session Timeout Forces Re Logon
    [Documentation]    SIMULATE-TIMEOUT is a mock-only transaction that stands in for
    ...    a real mainframe session/CICS timeout, without needing to wait it out.
    Logon To FNB    ${VALID_USER}    ${VALID_PASSWORD}
    ${screen}=    Send FNB Transaction    SIMULATE-TIMEOUT
    Should Contain    ${screen}    SESSION EXPIRED
    ${retry}=    Go To Account Inquiry    ${VALID_ACCOUNT_1}
    Should Contain    ${retry}    PLEASE LOGON FIRST

PF3 Logs User Off Cleanly
    Logon To FNB    ${VALID_USER}    ${VALID_PASSWORD}
    ${screen}=    Logoff From FNB
    Should Contain    ${screen}    SESSION ENDED
