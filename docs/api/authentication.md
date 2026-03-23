# Authentication

Aetharis uses JWT (JSON Web Tokens) for authentication with HS256 signing.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/auth/register` | Register a new account |
| POST | `/api/v1/auth/login` | Login and receive tokens |
| POST | `/api/v1/auth/refresh` | Refresh an expired access token |
| POST | `/api/v1/auth/logout` | Invalidate current tokens |
| GET | `/api/v1/auth/me` | Get current user info |
| PATCH | `/api/v1/auth/profile` | Update user profile |

## GDPR Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/auth/export` | Export all personal data |
| POST | `/api/v1/auth/delete-account` | Request account deletion |
| POST | `/api/v1/auth/cancel-deletion` | Cancel pending deletion |

## Authentication Flow

1. **Register** -- `POST /register` with username, email, password
2. **Login** -- `POST /login` returns `access_token` and `refresh_token`
3. **Authenticate** -- Include `Authorization: Bearer <access_token>` in requests
4. **Refresh** -- When the access token expires, use `POST /refresh` with the refresh token
5. **Logout** -- `POST /logout` invalidates the session

## Rate Limiting

Authentication endpoints are rate-limited to prevent brute force attacks:

- Login: limited per IP
- Token refresh: limited per IP
- GDPR export: limited per user
