# Administration

Admin features for managing users, roles, and system configuration.

## User Management

Administrators can:

- View all registered users
- Change user roles (admin, user, viewer)
- Purge user accounts (GDPR-compliant deletion)

## Cache Management

Clear cached data from external sources:

- Per-source cache clearing (CelesTrak, SpaceTrack, etc.)
- Full cache flush

## System Health

Monitor system components:

- API health checks (`/health/live`, `/health/ready`)
- Database connectivity
- Redis availability
- External data source status

## Access Control

Aetharis uses role-based access control with three roles:

| Role | Permissions |
|------|------------|
| **admin** | Full access: user management, cache control, formula editing |
| **user** | Module access, personal formula overrides, saved views |
| **viewer** | Read-only access to all modules |
