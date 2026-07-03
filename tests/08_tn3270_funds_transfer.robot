*** Settings ***
Documentation    Funds transfer scenarios against the VBank mock host, including
...              the insufficient-funds guard on the source account.
Resource         ../resources/tn3270_common.resource
Test Setup       Connect And Logon To VBank
Test Teardown    Disconnect From VBank Mainframe

*** Test Cases ***
Successful Transfer Updates Both Balances
    [Documentation]    Confirms the transfer actually moves money, not just that
    ...    a confirmation screen is shown.
    Perform Funds Transfer    ${VALID_ACCOUNT_2}    ${VALID_ACCOUNT_1}    100.00
    Page Should Contain String    TRANSFER COMPLETED
    Return To Main Menu
    Go To Account Inquiry    ${VALID_ACCOUNT_1}
    Page Should Contain String    5,350.75
    Return To Main Menu
    Go To Account Inquiry    ${VALID_ACCOUNT_2}
    Page Should Contain String    12,800.00

Transfer Exceeding Balance Is Rejected
    Perform Funds Transfer    ${VALID_ACCOUNT_1}    ${VALID_ACCOUNT_2}    9999999.00
    Page Should Contain String    INSUFFICIENT FUNDS

Transfer To Invalid Account Is Rejected
    Perform Funds Transfer    ${VALID_ACCOUNT_1}    9999    50.00
    Page Should Contain String    INVALID FROM/TO ACCOUNT

Transfer With Non Numeric Amount Is Rejected
    Perform Funds Transfer    ${VALID_ACCOUNT_1}    ${VALID_ACCOUNT_2}    ABC
    Page Should Contain String    AMOUNT MUST BE NUMERIC
