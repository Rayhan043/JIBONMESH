# JIBONMESH
A network-independent, AI-powered emergency response network for disaster situations.
Capstone project SE331 - Group 06, Daffodil International University.

Phones pass SOS messages to each other with no internet (Google Nearby Connections, multi-hop relay with unique
message IDs, hop limit and duplicate checks). When any phone finds internet it uploads the messages to a FastAPI
server, where an AI module sorts them by category and urgency and a Next.js dashboard shows them on a map.

```
mobile/      Flutter Android app (SOS form, SQLite, Nearby relay, auto sync, English/Bangla)
backend/     FastAPI + SQLAlchemy (sync API, auth, dashboard API, AI service, tests)
ai/          dataset generator, model training + comparison (4 algorithms), optional Bangla transformer
dashboard/   Next.js + TypeScript rescue dashboard (list, map, filters, review, status, resources)
docs/        architecture diagrams and test plan
```

**Start here: [SETUP.md](SETUP.md)** (step-by-step).

## Requirement coverage
| Proposal item | Where |
|---|---|
| O1/FR-01..03 SOS + location + local SQLite | `mobile/lib/screens/sos_screen.dart`, `services/db_service.dart`, `services/location_service.dart` |
| O2/FR-04,05 phone-to-phone relay | `mobile/lib/services/mesh_service.dart` |
| O3/FR-06 message ID, TTL, duplicate rejection | `mesh_service.dart`, `models/sos_message.dart` |
| FR-07 message status on phone | `mobile/lib/screens/messages_screen.dart` |
| O4/FR-08..10 auto upload, save once, hops + sync logs | `mobile/lib/services/sync_service.dart`, `backend/app/api.py` |
| O5/AI-01..07 classification, extraction, duplicates, logging | `backend/app/ai_service.py`, `ai/` |
| O6/FR-11,12 dashboard | `dashboard/` |
| Security: hashed passwords, roles, JWT | `backend/app/security.py` |
| Tests | `backend/tests/`, `docs/TEST_PLAN.md` |

## Honest limitations (also state these in the report)
- The Flutter app could not be compiled where this project was generated; run it and fix any first-run message (see SETUP.md, Troubleshooting).
- The training data is a synthetic starter set made from templates, so its scores are optimistic. Extend it with your own labelled messages before reporting results.
- The relay runs while the app is open (no Android foreground service yet).
- Langfuse tracing is not wired in; predictions are logged in the `ai_predictions` table with the model version.
- PostGIS is enabled in the Docker database, but distance checks currently use lat/lon with a haversine formula in Python.
- Configure unique `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `SECRET_KEY` and `SYNC_API_KEY` values locally before running the backend; use random values of at least 32 characters for the keys. Never commit `.env` files. This is a prototype, not a replacement for 999.
