*** Settings ***
Documentation    Account balance inquiry scenarios against the VBank mock host.
Resource         ../resources/tn3270_common.resource
Test Setup       Connect And Logon To VBank
Test Teardown    Disconnect From VBank Mainframe

*** Test Cases ***
Valid Account Returns Balance
    Go To Account Inquiry    ${VALID_ACCOUNT_1}
    Page Should Contain String    ACCOUNT  : ${VALID_ACCOUNT_1}
    Page Should Contain String    BALANCE

Nonexistent Account Is Rejected
    Go To Account Inquiry    9999
    Page Should Contain String    ACCOUNT 9999 NOT FOUND

PF3 Returns To Main Menu
    Go To Account Inquiry    ${VALID_ACCOUNT_1}
    Return To Main Menu
    Page Should Contain String    VBANK MAIN MENU
