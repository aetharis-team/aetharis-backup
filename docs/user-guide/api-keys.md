# API Keys

API keys allow programmatic access to the Aetharis REST API.

## Generating a Key

1. Log in to the Aetharis frontend
2. Navigate to Settings
3. Generate a new API key
4. Copy the key (it will not be shown again)

## Using the Key

Include the API key in the `Authorization` header:

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" \
  http://localhost:8000/api/v1/cosmic-queries/catalogs
```

## Key Management

- Keys can be revoked from the Settings page
- Each user can have multiple active keys
- Admin users can manage all API keys
