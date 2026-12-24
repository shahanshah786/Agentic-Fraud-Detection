# Fraud Playbook

PB-1 Account takeover: failed password, then password reset, then payment from the same new device means BLOCK.
PB-2 Travel: a known device in a new city with no failed login or reset is normally ALLOW.
PB-3 Large payment: above 50000 from a known device with no other risk signal means STEP_UP_AUTH.
PB-4 Shared attacker device: a device with confirmed fraud on another account means BLOCK.
PB-5 Card testing: a very small test_card charge after account risk signals means BLOCK.