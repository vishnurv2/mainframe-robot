*** Settings ***
Documentation    GUI-mode banking flow against the VBank mock host, driven with a
...              real, visible x3270 window (mock_server/fnb_mock_tnX3270.py) instead
...              of the headless s3270 emulator used by tests/06-09. Those suites
...              already cover the negative paths and edge cases against the same
...              mock protocol, so this suite sticks to the golden path across every
...              transaction and captures a screenshot at each step as visual
...              evidence of the GUI session.
Resource         ../resources/tn3270_gui_common.resource
Test Setup       Connect And Logon To VBank GUI
Test Teardown    Disconnect From VBank Mainframe GUI

*** Test Cases ***
Full Banking Session Via x3270 GUI
    Page Should Contain String    VBANK MAIN MENU

    Go To Account Inquiry GUI    ${VALID_ACCOUNT_1}
    Page Should Contain String    NAME     : JOHN Q PUBLIC
    Page Should Contain String    BALANCE  : USD     5,250.75
    Return To Main Menu GUI

    Perform Funds Transfer GUI    ${VALID_ACCOUNT_2}    ${VALID_ACCOUNT_1}    100.00
    Page Should Contain String    TRANSFER COMPLETED
    Return To Main Menu GUI

    Go To Account Inquiry GUI    ${VALID_ACCOUNT_1}
    Page Should Contain String    5,350.75
    Return To Main Menu GUI

    View Mini Statement GUI    ${VALID_ACCOUNT_1}
    Page Should Contain String    LAST 5 TRANSACTIONS FOR ACCOUNT ${VALID_ACCOUNT_1}
    Return To Main Menu GUI

    Logoff From VBank GUI
