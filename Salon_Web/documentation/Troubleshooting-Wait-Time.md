# Troubleshooting: Wait Time Mismatch Between Customer & Admin

## Symptoms

- **Customer App**: Shows 0 minutes wait time
- **Admin Dashboard**: Shows 20+ minutes for same service

## Root Cause Analysis

Both apps use the same formula, but they calculate at different stages:

### Customer App Flow
1. **Page Load**: Server renders initial wait time from `/booking` route using `get_wait_times_and_availability()`
2. **Every 15 seconds**: JavaScript calls `/wait_time` AJAX endpoint to refresh

### Admin Dashboard Flow
1. **Page Load**: Server renders appointment list with wait times calculated
2. **Every 10 seconds**: JavaScript calls `/live_data` AJAX endpoint to refresh

## Common Issues & Fixes

### 1. **Customer App Showing 0 on Page Load, But Updates After Refresh**

**Cause**: The `/booking` route is called BEFORE any bookings are made, or the `get_wait_times_and_availability()` function returns an empty count.

**Fix**: This is actually normal — the customer app calls the `/wait_time` endpoint via JavaScript every 15 seconds, which should show the correct value if bookings exist.

**Check**: Open browser DevTools (F12) → Network tab → Filter for `/wait_time` requests and verify the response shows `wait_minutes > 0`.

---

### 2. **Customer App Shows 0, But Admin Shows 20+ Minutes**

**Cause**: One of the following:

a) **Different Date Parameter**
   - Customer app sends: `date=2026-06-03` (ISO format from `new Date().toISOString()`)
   - Admin calculates: Today's date in Eastern timezone
   - If server and client timezones differ, they may count different dates

b) **Different Time Comparison**
   - Customer `/wait_time`: Only counts `BookingTime >= current_time_str`
   - Admin `/live_data`: Also uses `booking_time >= current_time`
   - If `current_time_str` formatting differs, results may vary

c) **Different Staff Counts**
   - Customer app: Reads `SalonStaffConfig` on each `/wait_time` call
   - Admin: Reads `SalonStaffConfig` on each `/live_data` call
   - If staff counts were changed between calls, results differ

d) **Status Filter Difference**
   - Both should count: `'Booked', 'waiting', 'walkin', 'checkedin'`
   - Verify in database that bookings have one of these statuses

---

### 3. **How to Debug**

#### Option A: Check Browser Console
1. Open customer app at `/booking?service=mens`
2. Press **F12** (DevTools)
3. Go to **Console** tab
4. The app logs wait-time data when it's fetched

#### Option B: Query Database Directly
```sql
-- Check Men's Haircut bookings for today
SELECT COUNT(*) as booking_count, 
       GROUP_CONCAT(DISTINCT Status) as statuses
FROM CustomerBookings 
WHERE DATE(BookingDate) = CURDATE() 
  AND BookingTime >= TIME('10:00:00')
  AND BookingTime <= TIME('23:30:00')
  AND Service_Type = "Men's Haircut"
  AND Status IN ('Booked', 'waiting', 'walkin', 'checkedin');

-- Check staff config
SELECT * FROM SalonStaffConfig;
```

#### Option C: Log the API Response
In `/Customer Application/Static/script.js`, after the fetch response:
```javascript
.then(data => {
    console.log('Wait Time API Response:', data); // Add this line
    const waitMinutes = (typeof data.wait_minutes === 'number') ? data.wait_minutes : ...
```

Then open DevTools and check the Console to see the exact API response.

---

### 4. **Timezone Check**

Both apps use **Eastern Time** (`America/New_York`).

**Verify your server timezone**:
```bash
# On the server/machine running the Flask apps
python3 -c "import time; print('Server TZ:', time.tzname)"
```

If the output is not Eastern Time, you may need to:
1. Set environment variable: `export TZ=America/New_York`
2. Or modify the apps to force UTC and convert to Eastern

---

### 5. **If None of the Above Works**

Enable debug logging in the customer app:

**File**: `Customer Application/Cust.py`

**Find and ensure debug logging is enabled**:
```python
app.logger.debug(
    'Wait API: service=%s date=%s location=%s current_time=%s count=%s ...',
    service_key, date, location, current_time_str, count, ...
)
```

**Check logs**:
```bash
# Run with debug enabled
python3 -u Cust.py 2>&1 | grep "Wait API"
```

This will show the exact parameters being used in the calculation.

---

## Expected Behavior

✅ **Correct**: Customer and admin show the same wait time ± 1-2 minutes (due to timing differences)

❌ **Wrong**: Customer shows 0 while admin shows 20+ (indicates a filtering or calculation difference)

---

## Quick Fixes to Try

1. **Hard refresh customer app**: `Ctrl+Shift+R` (Windows/Linux) or `Cmd+Shift+R` (Mac)
2. **Check current time on browser**: Open Console and run `new Date().toLocaleTimeString('en-US', { timeZone: 'America/New_York' })`
3. **Verify salon is open**: Check if current time is between 10:00 AM and 11:30 PM Eastern
4. **Clear browser cache**: Sites → Cookies → Clear all

---

**Last Updated**: June 3, 2026
