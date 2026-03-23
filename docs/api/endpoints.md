# API Endpoints

The full API reference is available via the interactive OpenAPI documentation
at `/docs` when running the backend server.

## Base URL

```
http://localhost:8000/api/v1
```

## Module Endpoints

| Module | Prefix | Description |
|--------|--------|-------------|
| Auth | `/auth` | Authentication and user management |
| Users | `/users` | User administration (admin only) |
| Admin | `/admin` | System administration |
| Cosmic Queries | `/cosmic-queries` | Orbital catalog queries |
| Discovery Engine | `/discovery-engine` | Rule-based anomaly detection |
| Launch Risk | `/launch-risk` | Launch risk assessment |
| Globe 3D | `/globe-3d` | 3D visualization data |
| Formulas | `/formulas` | Formula management |

## OpenAPI Schema

The OpenAPI 3.1 schema is available at:

- **Interactive docs (Swagger UI)**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **Raw JSON schema**: `http://localhost:8000/openapi.json`

## Common Response Patterns

### Success

```json
{
  "data": [...],
  "total": 42
}
```

### Error

```json
{
  "detail": "Error message",
  "error_code": "NOT_FOUND",
  "correlation_id": "uuid-v4"
}
```

All error responses include a `correlation_id` for debugging (also available
in the `X-Request-ID` response header).
