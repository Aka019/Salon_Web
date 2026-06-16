# Moonlight Hair Salon Runbook

Author: Sam Walnuts
Date: 2026-06-02

## Purpose
This runbook describes how to safely change salon operating hours, update wait-time calculation logic by service, and maintain secure configuration for the Moonlight Hair Salon apps.

## Files to update
- `Customer Application/Cust.py`
- `Admin Application/Admin_app.py`

## Change operating hours
### Admin dashboard
1. Open `Admin Application/Admin_app.py`.
2. Find the `SALON_OPEN` and `SALON_CLOSE` definitions.
3. Update these values to the desired opening and closing times.

Example:
```python
SALON_OPEN = time(9, 0)   # 9:00 AM
SALON_CLOSE = time(20, 0) # 8:00 PM
```

### Customer booking engine
1. Open `Customer Application/Cust.py`.
2. Locate the salon time window checks inside `get_wait_times_and_availability()` and the `/wait_time` route.
3. Ensure the open/close logic matches the values set in `Admin_app.py`.

## Change wait-time calculation by service
### Customer wait estimates
1. Open `Customer Application/Cust.py`.
2. Find the `service_durations` mapping in `get_wait_times_and_availability()`.
3. Update the min/max duration tuple for each service.

Example:
```python
service_durations = {
    "Men's Haircut": (20, 25),
    "Threading": (7, 12)
}
```

4. In the `/wait_time` route, adjust the `dur_min` and `dur_max` values when mapping `service_key` to the correct service.

### Admin wait estimates
1. Open `Admin Application/Admin_app.py`.
2. Find `calculate_service_specific_wait()`.
3. Update the `service_durations` dictionary for each service type.

Example:
```python
service_durations = {
    "Men's Haircut": 20,
    "Threading": 10,
    "Women's Threading": 10
}
```

4. If a new service is added, ensure it is mapped to the correct staff group and duration.

## Database configuration
### Use secure environment variables
Both apps use environment variables to configure database credentials.
Set these in your deployment environment:
- `DB_HOST`
- `DB_PORT`
- `DB_USER`
- `DB_PASSWORD`
- `DB_NAME`

Example:
```bash
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DB_USER=root
export DB_PASSWORD=SuperSecretPassword
export DB_NAME=PTH_Salon
```

### Why this matters
- Hardcoded database credentials are insecure and should not be committed to source control.
- Environment variables allow safer separation of configuration and code.

## Developer notes
- Both apps use parameterized SQL queries (`%s`) to prevent SQL injection.
- Keep admin and customer service names consistent across files.
- Remove or disable debug logging in production.
- If you update `service_durations` in one file, update the equivalent logic in the other file.

## Security best practices
- Run Flask in production mode, not development mode.
- Use HTTPS for all user-facing pages.
- Restrict database access to trusted network hosts.
- Do not expose internal logs or stack traces to customers.
- Keep dependencies and Python updated.

## Troubleshooting
- If wait estimates are inconsistent, verify both files use matching service duration values and the same open/close hours.
- If the app fails to connect to MySQL, check the environment variables and confirm the database is reachable.
- If search/reset behavior in admin is stale, refresh the page after reset and verify the `search` query is removed from the URL.
