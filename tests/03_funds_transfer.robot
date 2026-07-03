*** Settings ***
Documentation    Funds transfer scenarios between FNB accounts.
Resource         ../resources/fnb_screens.resource
Resource         ../resources/variables.resource
Test Setup       Connect And Logon As Valid User
Test Teardown    Close All Connections

*** Test Cases ***
Successful Transfer Between Own Accounts
    ${screen}=    Perform Funds Transfer    ${VALID_ACCOUNT_1}    ${VALID_ACCOUNT_2}    100.00
    Should Contain    ${screen}    TRANSFER COMPLETE
    Should Contain    ${screen}    CONFIRMATION NUMBER

Transfer Exceeding Balance Is Rejected
    [Documentation]    250.75 available on VALID_ACCOUNT_2; 5000.00 exceeds the balance
    ...    but stays under the per-transaction TRANSFER_LIMIT so this exercises the
    ...    "insufficient funds" check specifically, not the limit check.
    ${screen}=    Perform Funds Transfer    ${VALID_ACCOUNT_2}    ${VALID_ACCOUNT_1}    5000.00
    Should Contain    ${screen}    INSUFFICIENT FUNDS

Transfer Exceeding Per Transaction Limit Is Rejected
    ${screen}=    Perform Funds Transfer    ${VALID_ACCOUNT_1}    ${VALID_ACCOUNT_2}    15000.00
    Should Contain    ${screen}    TRANSFER LIMIT EXCEEDED

Transfer From Invalid Source Account Is Rejected
    ${screen}=    Perform Funds Transfer    5555555    ${VALID_ACCOUNT_2}    50.00
    Should Contain    ${screen}    INVALID SOURCE ACCOUNT

Transfer To Invalid Target Account Is Rejected
    ${screen}=    Perform Funds Transfer    ${VALID_ACCOUNT_1}    6666666    50.00
    Should Contain    ${screen}    INVALID TARGET ACCOUNT

Transfer With Zero Amount Is Rejected
    ${screen}=    Perform Funds Transfer    ${VALID_ACCOUNT_1}    ${VALID_ACCOUNT_2}    0
    Should Contain    ${screen}    MUST BE POSITIVE
