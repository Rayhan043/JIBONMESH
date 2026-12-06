# Test plan (proposal sections 2.3, 4 M9 and 5.4)

Record every result in a table (device models, Android versions, date) for the final report.

| ID | Test | How | Pass condition |
|---|---|---|---|
| T1 | SOS saved locally | Airplane mode ON (then turn Wi-Fi + Bluetooth back on), create SOS, force-close app, reopen | Message still in Messages tab; creating takes < 1 s |
| T2 | Two-phone relay | A and B near each other, no internet | B shows A's message with hop 1; measure time (target < 30 s) |
| T3 | Three-phone relay | A-B near, B-C near, A-C out of range | C shows message with hop 2 and path A,B,C |
| T4 | Duplicate blocked | A-B-C all close together | Each phone has the message exactly once; relay log shows no loop |
| T5 | TTL limit | Set TTL = 1 in Settings on A, repeat T3 | B receives it, C does not |
| T6 | Delayed sync | Give C internet only after T3 | Message appears on dashboard within 5-10 s; sync log shows 1 new |
| T7 | Upload from two phones | Give both B and C internet | Dashboard has the message once; second upload counted as duplicate |
| T8 | Failed upload retried | Stop backend, tap Upload now, restart backend | Next automatic retry uploads it |
| T9 | AI suggestion | Send Bangla, English and mixed messages | Category/urgency shown; operator can change them; original kept |
| T10 | Battery | Relay on, screen on, fixed 1 hour | Note % drain per hour for the report |
| T11 | Backend tests | `cd backend && python -m pytest` | all green |
