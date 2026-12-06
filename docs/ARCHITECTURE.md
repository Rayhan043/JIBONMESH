# JIBONMESH architecture

## Layers (proposal section 5.2)
| Layer | Implementation | Folder |
|---|---|---|
| Mobile | Flutter (Android), SQLite | `mobile/lib` |
| Mesh | Google Nearby Connections + custom store-and-forward (message ID, TTL, hop count, duplicate check) | `mobile/lib/services/mesh_service.dart` |
| Communication | JSON over HTTP(S), `POST /api/sync` | `mobile/lib/services/sync_service.dart`, `backend/app/api.py` |
| Data | PostgreSQL (SQLite for quick local runs) | `backend/app/models.py` |
| Intelligence | scikit-learn models or keyword-rule fallback, prediction log with model version | `backend/app/ai_service.py`, `ai/` |
| Action | Next.js dashboard | `dashboard/` |

```mermaid
flowchart LR
  A[Phone A\nSOS created] -- Nearby --> B[Phone B\nrelay] -- Nearby --> C[Phone C\nhas internet]
  C -- HTTPS POST /api/sync --> S[FastAPI]
  S --> D[(Database)]
  S --> AI[AI module\ncategory, urgency,\npeople, duplicates]
  D --> W[Next.js dashboard\nmap + list + status]
```

## Relay rules (the testable part)
```mermaid
flowchart TD
  R[Message received] --> V{valid JSON\nwith message_id?}
  V -- no --> X[ignore]
  V -- yes --> K{message_id already\nin local SQLite?}
  K -- yes --> X2[ignore - never forwarded again]
  K -- no --> S[store with hop_count+1\nand this phone added to path]
  S --> T{hop_count < ttl?}
  T -- no --> E[keep, do not forward]
  T -- yes --> F[send to all connected phones\nexcept the sender]
```
A newly connected phone is also given every stored message that still has hops left.

## Sync rules
1. The phone uploads all rows with `synced = 0` to `POST /api/sync` (header `X-API-Key`).
2. The server has a UNIQUE `message_id`: a message arriving from several phones is stored once.
3. The server answers with `accepted`, `duplicates`, `rejected`; the phone marks all three as done.
4. A failed upload changes nothing, so it is simply retried (every 30 s and when connectivity returns).

## Message record
`message_id (UUID), sender_id, text, category, urgency, latitude, longitude, created_at, hop_count, ttl, status, path`
On the server, `ai_category / ai_urgency` keep the original AI suggestion and `category / urgency` hold the
operator-reviewed values (AI-06). Every prediction is also logged in `ai_predictions` with the model version (AI-07).

## Database tables
`users, devices, sos_messages, message_hops, ai_predictions, sync_logs, resources`
