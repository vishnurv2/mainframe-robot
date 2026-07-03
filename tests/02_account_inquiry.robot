*** Settings ***
Documentation    Account inquiry (balance lookup) scenarios.
Resource         ../resources/fnb_screens.resource
Resource         ../resources/variables.resource
Test Setup       Connect And Logon As Valid User
Test Teardown    Close All Connections

*** Test Cases ***
Valid Account Returns Balance
    ${screen}=    Go To Account Inquiry    ${VALID_ACCOUNT_1}
    Should Contain    ${screen}    ACCOUNT NUMBER   : ${VALID_ACCOUNT_1}
    Should Contain    ${screen}    LEDGER BALANCE

Second Owned Account Returns Balance
    ${screen}=    Go To Account Inquiry    ${VALID_ACCOUNT_2}
    Should Contain    ${screen}    ACCOUNT NUMBER   : ${VALID_ACCOUNT_2}

Nonexistent Account Is Rejected
    ${screen}=    Go To Account Inquiry    9999999
    Should Contain    ${screen}    NOT FOUND

Account Owned By Another Customer Is Rejected
    [Documentation]    Confirms the mainframe enforces account-to-userid ownership -
    ...    a customer cannot inquire on someone else's account number.
    ${screen}=    Go To Account Inquiry    ${OTHER_ACCOUNT}
    Should Contain    ${screen}    NOT FOUND
