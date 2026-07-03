*** Settings ***
Documentation    Mini statement scenarios against the VBank mock host.
Resource         ../resources/tn3270_common.resource
Test Setup       Connect And Logon To VBank
Test Teardown    Disconnect From VBank Mainframe

*** Test Cases ***
Account With History Shows Transactions
    View Mini Statement    ${VALID_ACCOUNT_1}
    Page Should Contain String    LAST 5 TRANSACTIONS FOR ACCOUNT ${VALID_ACCOUNT_1}
    Page Should Contain String    PAYROLL DEPOSIT

Account With No History Shows No Activity
    View Mini Statement    ${VALID_ACCOUNT_2}
    Page Should Contain String    NO ACTIVITY FOR ACCOUNT ${VALID_ACCOUNT_2}
