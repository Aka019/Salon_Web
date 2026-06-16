# Wait Time Calculation Formula

## Overview

The wait time estimates are calculated identically in both the **Customer Application** and **Admin Dashboard** to ensure consistency across all user-facing displays.

## Formula

```
Estimated Wait Time (minutes) = (Count of Waiting Customers / Available Staff) × Service Duration
```

## Components

### 1. **Service Duration** (minutes per customer)

| Service Type | Duration |
|---|---|
| Men's Haircut | 15 minutes |
| Threading / Women's Threading | 10 minutes |

### 2. **Available Staff**

Staff counts are stored in the `SalonStaffConfig` table and retrieved at calculation time:

| Service Group | Default Staff |
|---|---|
| Men's Haircut Barbers | 3 |
| Women's Services Staff | 4 |

These can be updated by the salon owner in the **Admin Dashboard > Internal Settings**.

### 3. **Counting "Waiting Customers"**

Only bookings that meet ALL of these criteria are counted:

- **Date**: Today's date (Eastern US timezone)
- **Time**: Between salon opening (10:00 AM) and closing (11:30 PM)
- **Status**: One of `'Booked'`, `'waiting'`, `'walkin'`, `'checkedin'`
- **Location**: Matches the requested location (default: "Moonlight Hair Salon")

**Important**: For the customer app, only bookings with **time >= current time** are counted (upcoming appointments only).

## Example

**Scenario**: Customer is checking wait time for Men's Haircut at 2:30 PM today.

- Count of upcoming Men's Haircut bookings: **6 customers**
- Available barbers: **3**
- Service duration: **15 minutes**

```
Wait Time = (6 / 3) × 15 = 2 × 15 = 30 minutes
```

## Implementation Details

### Admin Dashboard (`Admin_app.py`)

**Function**: `calculate_service_specific_wait(appointments, service_type, staff_config)`

1. Filters the provided `appointments` list by `service_type`
2. Counts bookings with status in `['Booked', 'waiting', 'walkin', 'checkedin']`
3. Retrieves available staff from `staff_config`
4. Applies the formula: `(count / available_staff) × service_duration`

**Route**: `/live_data` (called every 10 seconds by dashboard JavaScript)

### Customer Application (`Cust.py`)

**Function**: `calculate_estimated_wait(count, staff_count, duration_min, duration_max)`

Takes pre-counted bookings and applies the same formula.

**Route**: `/wait_time` (AJAX endpoint called when customer selects a service)

- Queries the database directly for count of matching bookings
- Filters by date, time range, status, service type, and location
- Retrieves staff count from `SalonStaffConfig`
- Applies the formula using `calculate_estimated_wait()`

## Timezone Handling

**All calculations use Eastern US timezone** (`America/New_York`)

- Database stores times in `TIME` format (no timezone info)
- Server converts current time to Eastern before comparisons
- Ensures both customer and admin see the same wait time regardless of server timezone

## Debugging

If customer app shows **0 minutes** while admin dashboard shows **20+ minutes**:

1. **Verify the time filter**: Check if `current_time_str` in the customer `/wait_time` endpoint is correctly formatted
2. **Check booking counts**: Query the database directly:
   ```sql
   SELECT COUNT(*) FROM CustomerBookings 
   WHERE DATE(BookingDate) = CURDATE() 
   AND BookingTime >= CURTIME() 
   AND Status IN ('Booked','waiting','walkin','checkedin')
   AND Service_Type = "Men's Haircut"
   AND Location = "Moonlight Hair Salon";
   ```
3. **Verify staff config**: Ensure the `SalonStaffConfig` table has the correct staff counts
4. **Check timezone**: Confirm the server's system timezone and `pytz` are both set to `America/New_York`

## Last Updated

June 3, 2026
