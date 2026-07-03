*** Settings ***
Documentation    Transaction history browsing, including PF7/PF8 paging.
Resource         ../resources/fnb_screens.resource
Resource         ../resources/variables.resource
Test Setup       Connect And Logon As Valid User
Test Teardown    Close All Connections

*** Test Cases ***
History Shows Most Recent Transactions First Page
    ${screen}=    View Transaction History    ${VALID_ACCOUNT_1}
    Should Contain    ${screen}    TRANSACTIONS 1-3 OF 4

Paging Forward Shows Remaining Transactions
    View Transaction History    ${VALID_ACCOUNT_1}
    ${screen}=    Go To Next History Page
    Should Contain    ${screen}    TRANSACTIONS 4-4 OF 4

Paging Backward Returns To First Page
    View Transaction History    ${VALID_ACCOUNT_1}
    Go To Next History Page
    ${screen}=    Go To Previous History Page
    Should Contain    ${screen}    TRANSACTIONS 1-3 OF 4

Account With No Transactions Shows Empty Message
    ${screen}=    View Transaction History    ${VALID_ACCOUNT_3}
    Should Contain    ${screen}    NO TRANSACTIONS FOUND
