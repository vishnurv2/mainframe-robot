*** Settings ***
Documentation    Shared data for the FNB mainframe mock test suites.
...              Override MOCK_HOST/MOCK_PORT at the command line (-v MOCK_HOST:...)
...              or via environment variables of the same name when running on
...              HyperExecute, if the mock server is not reachable on localhost.

*** Variables ***
${MOCK_HOST}            127.0.0.1
${MOCK_PORT}            3271
${TELNET_TIMEOUT}       10 seconds
${SCREEN_MARKER}        @@SCREEN-END@@

${VALID_USER}           JSMITH01
${VALID_PASSWORD}       Passw0rd1
${VALID_ACCOUNT_1}      1001
${VALID_ACCOUNT_2}      1002
${VALID_ACCOUNT_3}      1003

${OTHER_USER}           MDOE0002
${OTHER_PASSWORD}       Passw0rd2
${OTHER_ACCOUNT}        2001

${LOCKED_USER}          LOCKED03
${LOCKED_PASSWORD}      Passw0rd3
