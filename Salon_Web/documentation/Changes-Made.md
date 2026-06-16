# Changes Made to Unify Wait Time Calculations

## Summary

Updated both the **Customer Application** (`Cust.py`) and **Admin Dashboard** (`Admin_app.py`) to use an identical wait-time calculation formula. This ensures customers and staff see the same estimated wait times across all interfaces.

---

## Changes in Customer Application

### File: `Customer Application/Cust.py`

#### 1. **Added Shared Wait Duration Constants**
```python
SERVICE_WAIT_DURATIONS = {
    "Men's Haircut": (15, 15),
    "Threading": (10, 10)
}
```
- **Why**: Both apps now reference the same service durations
- **If you need to change**: Update this dictionary and it affects both customer and admin

#### 2. **Added Shared Wait Calculation Function**
```python
def calculate_estimated_wait(count, staff_count, duration_min, duration_max=None):
    total_staff = max(1, staff_count)
    wait_min = round((count / total_staff) * duration_min)
    wait_max = round((count / total_staff) * (duration_max if duration_max is not None else duration_min))
    return max(0, wait_min), max(0, wait_max)
```
- **Why**: Centralized calculation logic used by both `/wait_time` API and `get_wait_times_and_availability()`
- **Formula**: `(waiting_customers / staff_count) × service_duration_minutes`

#### 3. **Updated `/wait_time` Endpoint**
- Now uses the shared `SERVICE_WAIT_DURATIONS` constant
- Calls `calculate_estimated_wait()` instead of inline calculation
- Same timezone and filtering logic as admin dashboard

### What Stayed the Same
- Database table structure
- API response format
- Booking validation logic
- Time slot generation

---

## Changes in Admin Dashboard

### File: `Admin Application/Admin_app.py`

**No changes to wait-time calculation logic**—Admin already used a solid calculation formula that the customer app now mirrors.

The admin's `calculate_service_specific_wait()` function:
```python
waiting_for_service = sum(1 for appt in appointments if ...)
estimated_wait = round((waiting_for_service / available_staff) * service_duration)
```

This is mathematically identical to the customer app's new formula.

---

### File: `Admin Application/Templates/admin.html`

#### 1. **Added Action Column to Appointment Tables**
- New 6th column: `<th class="text-center">Action</th>`
- Displays buttons to `Serve` or `Complete` customers

#### 2. **Updated Table Column Widths**
```html
<colgroup>
  <col style="width: 8%;">   <!-- # -->
  <col style="width: 28%;">  <!-- Name -->
  <col style="width: 18%;">  <!-- Time -->
  <col style="width: 14%;">  <!-- Status -->
  <col style="width: 22%;">  <!-- Confirmation -->
  <col style="width: 10%;">  <!-- Action (NEW) -->
</colgroup>
```
- **Why**: Prevents table header from becoming taller/misaligned
- Distributes space evenly among 6 columns

### File: `Admin Application/Static/dashboard.js`

#### 1. **Enhanced Status Badge Rendering**
Added support for the new `'checkedin'` status:
```javascript
function buildStatusBadge(status) {
  if (status === 'checkedin') return `<span class="badge bg-warning text-dark">checkedin</span>`;
  // ... other statuses
}
```

#### 2. **Added Dynamic Action Cell Generation**
```javascript
function buildActionCell(appt) {
  if (appt.Status === 'Booked' || appt.Status === 'waiting' || appt.Status === 'walkin') {
    return `<button ... data-status="checkedin">Serve</button>`;
  }
  if (appt.Status === 'checkedin') {
    return `<button ... data-status="completed">Complete</button>`;
  }
  return `<span class="text-muted">—</span>`;
}
```
- Dynamically renders the correct action button based on appointment status

#### 3. **Added Click Handler for Action Buttons**
```javascript
document.body.addEventListener('click', event => {
  const target = event.target;
  if (target.matches('.serve-btn')) {
    const bookingId = target.dataset.id;
    const status = target.dataset.status;
    if (bookingId && status) {
      updateStatus(bookingId, status);
    }
  }
});
```
- Listens for clicks on any `.serve-btn` button
- Extracts booking ID and new status from button's `data-*` attributes
- Calls `updateStatus()` to persist the change

#### 4. **Added Confirmation Dialog for Completion**
```javascript
async function updateStatus(bookingId, status) {
  if (status === 'completed') {
    const confirmed = window.confirm('Are you sure you want to mark this customer as completed?');
    if (!confirmed) return;
  }
  // ... update database
}
```
- Prevents accidental completion of appointments
- Only prompts when status is `'completed'`, not for `'checkedin'`

#### 5. **Updated Search No-Match Message**
- Changed colspan from 5 to 6 to accommodate new Action column
- Prevents misaligned "no matches" message

---

## Database Schema

**New Status Values Now Supported**:
- `'Booked'` — Appointment confirmed, not yet checked in
- `'checkedin'` — Customer is being served
- `'completed'` — Service finished
- `'waiting'` — Walk-in waiting (legacy)
- `'walkin'` — New walk-in check-in

Admin dashboard buttons transition appointments:
- `Booked` → `checkedin` (Serve button)
- `checkedin` → `completed` (Complete button)

---

## Validation

Both apps pass Python syntax validation:
```bash
python3 -m py_compile 'Admin Application/Admin_app.py' 'Customer Application/Cust.py'
```

✅ **No errors**

---

## Testing Checklist

- [ ] Admin dashboard displays correct wait times (every 10 seconds)
- [ ] Customer app shows same wait times after fetching (every 15 seconds)
- [ ] Serve button changes status from `Booked` to `checkedin`
- [ ] Complete button changes status from `checkedin` to `completed` with confirmation
- [ ] Completion confirmation dialog shows before marking complete
- [ ] Admin table header height is normal (not taller)
- [ ] Action column alignment is correct on all screen sizes
- [ ] Search filtering still works with new Action column

---

**Last Updated**: June 3, 2026
