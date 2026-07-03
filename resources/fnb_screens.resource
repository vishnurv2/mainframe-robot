*** Settings ***
Documentation    Screen/transaction-level keywords built on top of common.resource,
...              named after the business action rather than the raw transaction code.
Resource         common.resource

*** Keywords ***
Connect And Logon As Valid User
    Connect To FNB Mainframe
    Logon To FNB    ${VALID_USER}    ${VALID_PASSWORD}

Go To Account Inquiry
    [Arguments]    ${account}
    ${screen}=    Send FNB Transaction    INQUIRY ${account}
    RETURN    ${screen}

Perform Funds Transfer
    [Arguments]    ${from_account}    ${to_account}    ${amount}
    ${screen}=    Send FNB Transaction    TRANSFER ${from_account} ${to_account} ${amount}
    RETURN    ${screen}

View Transaction History
    [Arguments]    ${account}
    ${screen}=    Send FNB Transaction    HISTORY ${account}
    RETURN    ${screen}

Go To Next History Page
    ${screen}=    Send FNB Transaction    PF8
    RETURN    ${screen}

Go To Previous History Page
    ${screen}=    Send FNB Transaction    PF7
    RETURN    ${screen}

Logoff From FNB
    ${screen}=    Send FNB Transaction    PF3
    RETURN    ${screen}
