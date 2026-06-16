// ============ Live Time ============
function updateClock() {
  const options = {
    timeZone: 'America/New_York',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true
  };
  const now = new Date();
  const clock = document.getElementById('clock');
  if (clock) {
    clock.innerText = now.toLocaleTimeString('en-US', options);
  }
}
setInterval(updateClock, 1000);
updateClock();

async function refreshDashboard() {
  try {
    const searchInput = document.getElementById('appointmentSearchInput');
    const query = searchInput ? `?search=${encodeURIComponent(searchInput.value.trim())}` : '';
    const response = await fetch(`/live_data${query}`);
    const data = await response.json();

    const totalBooked = document.getElementById('totalBooked');
    const upcomingCount = document.getElementById('upcomingCount');
    const mensWait = document.getElementById('mensWait');
    const womensWait = document.getElementById('womensWait');
    const waitingCount = document.getElementById('waitingCount');
    const menCount = document.getElementById('menCount');
    const womenCount = document.getElementById('womenCount');
    const avgWait = document.getElementById('avgWait');
    const mensHaircutCount = document.getElementById('mensHaircutCount');
    const threadingCount = document.getElementById('threadingCount');
    const otherServicesCount = document.getElementById('otherServicesCount');

    if (totalBooked) totalBooked.innerText = data.total_booked;
    if (upcomingCount) upcomingCount.innerText = data.upcoming_count || 0;
    if (mensWait) mensWait.innerText = `${data.mens_haircut_wait || 0} min`;
    if (womensWait) womensWait.innerText = `${data.womens_threading_wait || 0} min`;
    if (waitingCount) waitingCount.innerText = data.waiting_count || 0;
    if (menCount && data.staff_config) menCount.innerText = data.staff_config["Men's Haircut Barbers"];
    if (womenCount && data.staff_config) womenCount.innerText = data.staff_config["Women's Services Staff"];
    if (avgWait) avgWait.innerText = `${data.avg_wait_minutes || 0} min`;
    if (mensHaircutCount) mensHaircutCount.innerText = data.mens_haircut_count || 0;
    if (threadingCount) threadingCount.innerText = data.threading_count || 0;
    if (otherServicesCount) otherServicesCount.innerText = data.other_services_count || 0;

    updateServiceTable('Men\'s Haircut', data.appointments);
    updateServiceTable('Threading', data.appointments);
    updateSpecialBookings(data.special_bookings || []);
    applyAppointmentSearchFilter();
  } catch (error) {
    console.error('Error refreshing data:', error);
  }
}

function buildStatusBadge(status) {
  if (status === 'Booked') return `<span class="badge bg-success">${status}</span>`;
  if (status === 'Completed') return `<span class="badge bg-primary">${status}</span>`;
  if (status === 'checkedin') return `<span class="badge bg-warning text-dark">${status}</span>`;
  return `<span class="badge bg-secondary">${status}</span>`;
}

function buildActionCell(appt) {
  if (appt.Status === 'Booked' || appt.Status === 'waiting' || appt.Status === 'walkin') {
    return `<button type="button" class="btn btn-circle complete-btn" data-id="${appt.BookingID}" title="Mark as completed">✓</button>`;
  }
  return `<span class="text-muted">—</span>`;
}

function updateServiceTable(serviceType, appointments) {
  const table = [...document.querySelectorAll('.appointment-table')].find(t => t.dataset.service === serviceType);
  if (!table) return;

  const tbody = table.querySelector('.appointment-tbody');
  if (!tbody) return;

  const filtered = appointments.filter(appt => appt.Service_Type === serviceType);
  tbody.innerHTML = '';

  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4"><em>No ${serviceType.toLowerCase()} appointments</em></td></tr>`;
    return;
  }

  filtered.forEach((appt, index) => {
    const row = document.createElement('tr');
    row.className = 'appointment-row';
    row.dataset.id = appt.BookingID || '';
    row.dataset.name = appt.FullName.toLowerCase();
    row.dataset.phone = appt.PhoneNumber || '';
    row.dataset.confirmation = appt.ConfirmationNumber || '';
    row.innerHTML = `
      <td class="text-center" style="padding: 0.5rem;">
        <span class="badge bg-primary rounded-circle" style="width: 2rem; height: 2rem; display: inline-flex; align-items: center; justify-content: center; font-size: 1rem; font-weight: 700;">${index + 1}</span>
      </td>
      <td><strong>${appt.FullName}</strong></td>
      <td class="text-center"><span class="badge bg-info">${appt.BookingTimeStr}</span></td>
      <td class="text-center">${buildStatusBadge(appt.Status)}</td>
      <td><code class="text-monospace small">${appt.ConfirmationNumber}</code></td>
      <td class="text-center">${buildActionCell(appt)}</td>
    `;
    tbody.appendChild(row);
  });
}

function applyAppointmentSearchFilter() {
  const searchInput = document.getElementById('appointmentSearchInput');
  if (!searchInput) return;

  const searchTerm = searchInput.value.toLowerCase().trim();
  const tables = document.querySelectorAll('.appointment-table');

  tables.forEach(table => {
    const rows = table.querySelectorAll('.appointment-row');
    let visibleCount = 0;

    rows.forEach(row => {
      const customerName = row.getAttribute('data-name') || '';
      const customerPhone = row.getAttribute('data-phone') || '';
      const confirmation = row.getAttribute('data-confirmation') || '';
      const matches = [customerName, customerPhone, confirmation].some(value => value.toLowerCase().includes(searchTerm));

      if (searchTerm === '' || matches) {
        row.style.display = '';
        visibleCount++;
      } else {
        row.style.display = 'none';
      }
    });

    const tbody = table.querySelector('.appointment-tbody');
    if (!tbody) return;
    const existingEmpty = tbody.querySelector('.no-match-row');

    if (visibleCount === 0) {
      if (!existingEmpty) {
        tbody.insertAdjacentHTML('beforeend', '<tr class="no-match-row"><td colspan="6" class="text-center text-muted py-4"><em>No matches found</em></td></tr>');
      }
    } else if (existingEmpty) {
      existingEmpty.remove();
    }
  });
}

function updateSpecialBookings(specialBookings) {
  const tbody = document.getElementById('specialBookingsBody');
  if (!tbody) return;

  tbody.innerHTML = '';
  if (specialBookings.length === 0) {
    tbody.innerHTML = `<tr><td colspan="4" class="text-center text-muted py-4"><em>No special bookings today.</em></td></tr>`;
    return;
  }

  specialBookings.forEach(appt => {
    const row = document.createElement('tr');
    row.innerHTML = `
      <td><strong>${appt.FullName}</strong></td>
      <td>${appt.Service_Type}</td>
      <td><span class="badge bg-warning text-dark">${appt.StaffAssignment || 'Any'}</span></td>
      <td><span class="badge bg-info">${appt.BookingTimeStr}</span></td>
    `;
    tbody.appendChild(row);
  });
}

async function updateStatus(bookingId, status) {
  const confirmed = window.confirm('Mark customer as completed and remove from dashboard?');
  if (!confirmed) {
    return;
  }

  try {
    await fetch(`/update_status_ajax/${bookingId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: `status=${encodeURIComponent(status)}`
    });
    refreshDashboard();
  } catch (err) {
    console.error('Failed to update status:', err);
  }
}

document.body.addEventListener('click', event => {
  const target = event.target;
  if (target.matches('.complete-btn')) {
    const bookingId = target.dataset.id;
    if (bookingId) {
      updateStatus(bookingId, 'completed');
    }
  }
});

const appointmentSearchInput = document.getElementById('appointmentSearchInput');
const resetSearchButton = document.getElementById('resetSearchButton');

if (appointmentSearchInput) {
  appointmentSearchInput.addEventListener('input', applyAppointmentSearchFilter);
}

if (resetSearchButton) {
  resetSearchButton.addEventListener('click', () => {
    if (appointmentSearchInput) {
      appointmentSearchInput.value = '';
    }
    if (window.history && window.history.replaceState) {
      const cleanUrl = window.location.origin + window.location.pathname + '?tab=dashboard';
      window.history.replaceState({}, '', cleanUrl);
    }
    refreshDashboard();
  });
}

setInterval(refreshDashboard, 10000);
refreshDashboard();
