# LegalShield API reference

Interactive documentation with request and response bodies: `/docs`.

- Send JSON (`Content-Type: application/json`); the two proof-document uploads use multipart form data.
- Protected endpoints need `Authorization: Bearer <access_token>`. Renew with `POST /api/v1/auth/refresh`.
- `/api/v1/admin/*` is for active administrators; `/api/v1/chat/*` is for citizens.
- Errors: `{"detail": ..., "error": {"status": 401, "message": "..."}}`.

## System

| Method | Path | Action | Access |
|---|---|---|---|
| `GET` | `/api/v1/health` | Health | Public |
| `GET` | `/` | Index | Public |
| `GET` | `/health` | Liveness | Public |

## Auth

| Method | Path | Action | Access |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Register | Public |
| `POST` | `/api/v1/auth/register/professional` | Register Professional | Public |
| `POST` | `/api/v1/auth/otp/request` | Request Otp | Optional bearer token |
| `POST` | `/api/v1/auth/otp/verify` | Verify Otp | Public |
| `POST` | `/api/v1/auth/password/verify-code` | Verify Password Reset Code | Public |
| `POST` | `/api/v1/auth/password/reset` | Reset Password | Public |
| `POST` | `/api/v1/auth/login` | Login | Public |
| `POST` | `/api/v1/auth/refresh` | Refresh | Public |
| `POST` | `/api/v1/auth/logout` | Logout | Optional bearer token |

## Users

| Method | Path | Action | Access |
|---|---|---|---|
| `GET` | `/api/v1/users/me` | Get Profile | Bearer token |
| `DELETE` | `/api/v1/users/me` | Delete Account | Bearer token |
| `PATCH` | `/api/v1/users/me` | Update Profile | Bearer token |
| `GET` | `/api/v1/users/me/proof-document` | Get Own Proof Document | Bearer token |
| `POST` | `/api/v1/users/me/proof-document` | Upload Proof Document | Bearer token |

## Devices

| Method | Path | Action | Access |
|---|---|---|---|
| `GET` | `/api/v1/users/me/devices` | List Devices | Bearer token |
| `POST` | `/api/v1/users/me/devices` | Register Device | Bearer token |
| `DELETE` | `/api/v1/users/me/devices/{device_id}` | Revoke Device | Bearer token |

## Emergency contacts

| Method | Path | Action | Access |
|---|---|---|---|
| `GET` | `/api/v1/users/me/emergency-contacts` | List Emergency Contacts | Bearer token |
| `POST` | `/api/v1/users/me/emergency-contacts` | Create Emergency Contact | Bearer token |
| `PATCH` | `/api/v1/users/me/emergency-contacts/{contact_id}` | Update Emergency Contact | Bearer token |
| `DELETE` | `/api/v1/users/me/emergency-contacts/{contact_id}` | Delete Emergency Contact | Bearer token |

## Chat

| Method | Path | Action | Access |
|---|---|---|---|
| `POST` | `/api/v1/chat/messages` | Chat Message | Bearer token |
| `GET` | `/api/v1/chat/sessions` | List Sessions | Bearer token |
| `GET` | `/api/v1/chat/sessions/{session_id}` | Get Session | Bearer token |
| `DELETE` | `/api/v1/chat/sessions/{session_id}` | Delete Session | Bearer token |

## Sections

| Method | Path | Action | Access |
|---|---|---|---|
| `GET` | `/api/v1/sections/search` | Search | Bearer token |
| `GET` | `/api/v1/sections/{law}/{number}` | Lookup | Bearer token |

## Lawyers

| Method | Path | Action | Access |
|---|---|---|---|
| `GET` | `/api/v1/lawyers` | List Lawyers | Bearer token |
| `GET` | `/api/v1/lawyers/cities` | Directory Cities | Bearer token |
| `GET` | `/api/v1/lawyers/sos-responders` | Get Sos Responders | Bearer token |
| `GET` | `/api/v1/lawyers/{lawyer_id}` | Get Lawyer | Bearer token |
| `GET` | `/api/v1/organisations` | List Organisations | Bearer token |

## Admin

| Method | Path | Action | Access |
|---|---|---|---|
| `GET` | `/api/v1/admin/users` | List Users | Bearer token |
| `GET` | `/api/v1/admin/users/{user_id}` | Get User | Bearer token |
| `GET` | `/api/v1/admin/users/{user_id}/proof-document` | Get Proof Document | Bearer token |
| `GET` | `/api/v1/admin/requests` | Pending Admin Requests | Bearer token |
| `POST` | `/api/v1/admin/requests/{user_id}/approve` | Approve Admin Request | Bearer token |
| `POST` | `/api/v1/admin/requests/{user_id}/reject` | Reject Admin Request | Bearer token |
| `PATCH` | `/api/v1/admin/users/{user_id}/status` | Update User Status | Bearer token |
| `GET` | `/api/v1/admin/sections` | Admin List Sections | Bearer token |
| `POST` | `/api/v1/admin/sections` | Admin Create Section | Bearer token |
| `GET` | `/api/v1/admin/sections/{section_id}` | Admin Get Section | Bearer token |
| `PATCH` | `/api/v1/admin/sections/{section_id}` | Admin Update Section | Bearer token |
