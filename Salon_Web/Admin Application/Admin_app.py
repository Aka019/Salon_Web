# Author: Sam Walnuts
# Purpose: Admin dashboard for managing salon appointments and wait estimates.
# Security: Database credentials are sourced from environment variables when available.
from flask import Flask, render_template, request, jsonify, redirect, url_for
from datetime import datetime, date, time
import mysql.connector
import pytz
import os

app = Flask(__name__)

# ------------------------
# MySQL Connection Config
# ------------------------
# Update host/user/password if your environment differs
DEFAULT_LOCATION = 'Moonlight Hair Salon'
DEFAULT_SERVICE_SETTINGS = [
    ("Men's Haircut Barbers", 3),
    ("Women's Services Staff", 4)
]

db_config = {
    'host': os.environ.get('DB_HOST', '127.0.0.1'),
    'port': int(os.environ.get('DB_PORT', 3306)),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', 'Testroot'),
    'database': os.environ.get('DB_NAME', 'PTH_Salon')
}

def get_db_connection():
    """Return a new MySQL connection using environment-controlled credentials."""
    return mysql.connector.connect(**db_config)


def init_customer_bookings_table():
    """Initialize the CustomerBookings table if it doesn't exist"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS CustomerBookings (
                BookingID INT AUTO_INCREMENT PRIMARY KEY,
                FullName VARCHAR(100) NOT NULL,
                PhoneNumber VARCHAR(15) NOT NULL,
                BookingDate DATE NOT NULL,
                BookingTime TIME NOT NULL,
                ConfirmationNumber VARCHAR(40) NOT NULL,
                CreatedAt DATETIME DEFAULT CURRENT_TIMESTAMP,
                Service_Type VARCHAR(100) NOT NULL,
                Status VARCHAR(100) NOT NULL DEFAULT 'Booked',
                Location VARCHAR(100) NOT NULL DEFAULT 'Moonlight Hair Salon',
                BookingType VARCHAR(50) NOT NULL DEFAULT 'quick',
                StaffAssignment VARCHAR(100),
                UNIQUE KEY UQ_CustomerBookings_Confirmation (ConfirmationNumber)
            )
        """)
        
        # Add missing columns if table already exists
        cursor.execute("SHOW COLUMNS FROM CustomerBookings LIKE 'BookingType'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE CustomerBookings ADD COLUMN BookingType VARCHAR(50) NOT NULL DEFAULT 'quick'")
        
        cursor.execute("SHOW COLUMNS FROM CustomerBookings LIKE 'StaffAssignment'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE CustomerBookings ADD COLUMN StaffAssignment VARCHAR(100)")
        
        conn.commit()
        cursor.close()
        conn.close()
    except mysql.connector.Error as err:
        print(f"Error initializing CustomerBookings table: {err}")


def init_staff_config():
    """Ensure the staff configuration table exists and populate default service capacities."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS SalonStaffConfig (
            ConfigID INT AUTO_INCREMENT PRIMARY KEY,
            ServiceGroup VARCHAR(100) NOT NULL UNIQUE,
            ResourceCount INT NOT NULL DEFAULT 1,
            UpdatedAt DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

    for service_group, resource_count in DEFAULT_SERVICE_SETTINGS:
        cursor.execute("""
            INSERT INTO SalonStaffConfig (ServiceGroup, ResourceCount)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE ResourceCount = ResourceCount
        """, (service_group, resource_count))
    conn.commit()
    cursor.close()
    conn.close()


def get_staff_config():
    init_staff_config()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT ServiceGroup, ResourceCount FROM SalonStaffConfig")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return {row['ServiceGroup']: row['ResourceCount'] for row in rows}


# ------------------------
# Salon Hours Configuration
# ------------------------
# 💡 You can change these hours anytime to reflect your salon's working time
SALON_OPEN = time(10, 0)   # 10:00 AM
SALON_CLOSE = time(23, 30) # 11:30 PM


# ------------------------
# Fetch Today's Appointments
# ------------------------
def get_todays_appointments(search='', location=''):
    eastern = pytz.timezone('US/Eastern')
    today_date = datetime.now(eastern).strftime('%Y-%m-%d')
    
    # Get current time in Eastern timezone so today is computed in salon local time.
    current_time = datetime.now(eastern).time()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = "SELECT * FROM CustomerBookings WHERE DATE(BookingDate) = %s"
    params = [today_date]

    if location:
        query += " AND Location = %s"
        params.append(location)

    if search:
        query += " AND (FullName LIKE %s OR PhoneNumber LIKE %s OR Service_Type LIKE %s OR ConfirmationNumber LIKE %s)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%"])

    query += " ORDER BY BookingTime ASC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    appointments = []
    for r in rows:
        booking_time = datetime.strptime(str(r['BookingTime']), '%H:%M:%S').time()
        if SALON_OPEN <= booking_time <= SALON_CLOSE:
            r['BookingTimeStr'] = booking_time.strftime('%I:%M %p')
            r['IsPast'] = booking_time < current_time  # Mark past appointments
            if search:
                # For search, include all matching appointments for today, including completed or missed ones
                appointments.append(r)
            else:
                # If not searching, only show upcoming active appointments
                if r['Status'] != 'completed' and booking_time >= current_time:
                    appointments.append(r)

    total_booked = len([r for r in rows if r['Status'] != 'completed'])
    waiting_count = sum(1 for r in rows if r['Status'] in ['waiting', 'walkin', 'checkedin'] and datetime.strptime(str(r['BookingTime']), '%H:%M:%S').time() >= current_time)

    return appointments, total_booked, waiting_count, today_date


def calculate_estimated_wait(waiting_count, staff_config):
    total_staff = max(1, staff_config.get("Men's Haircut Barbers", 3) + staff_config.get("Women's Services Staff", 4))
    avg_time_per_customer = 18
    return round((waiting_count / total_staff) * avg_time_per_customer)


def calculate_service_specific_wait(appointments, service_type, staff_config):
    """Calculate wait time for specific service types"""
    # Service duration estimates (in minutes)
    service_durations = {
        "Men's Haircut": 15,
        "Women's Threading": 10,
        "Threading": 10,
        "Women's Haircut": 25,
        "Hair Coloring": 45,
        "Hair Designing": 35,
        "Bridal Makeup": 60,
        "Hair Treatment": 30,
        "Children Haircut": 12,
        "Waxing": 15
    }
    
    # Staff counts for each service
    if service_type in ["Men's Haircut"]:
        available_staff = staff_config.get("Men's Haircut Barbers", 3)
    elif service_type in ["Women's Threading", "Women's Haircut", "Hair Coloring", "Hair Designing", "Bridal Makeup", "Hair Treatment", "Threading"]:
        available_staff = staff_config.get("Women's Services Staff", 4)
    else:
        available_staff = max(1, staff_config.get("Men's Haircut Barbers", 1) + staff_config.get("Women's Services Staff", 1))
    
    # Count waiting customers for this service (handle both "Threading" and "Women's Threading")
    waiting_for_service = sum(1 for appt in appointments 
                             if (appt['Service_Type'] == service_type or 
                                 (service_type == "Women's Threading" and appt['Service_Type'] == "Threading")) 
                             and appt['Status'] in ['Booked', 'waiting', 'walkin', 'checkedin'])
    
    service_duration = service_durations.get(service_type, service_durations.get("Threading", 15))
    estimated_wait = round((waiting_for_service / max(1, available_staff)) * service_duration)
    
    return max(0, estimated_wait)


# ------------------------
# Owner Dashboard Page
# ------------------------
@app.route('/')
def owner_dashboard():
    # Initialize database tables on first access
    init_customer_bookings_table()
    
    search = request.args.get('search', '').strip()
    selected_tab = request.args.get('tab', 'dashboard')

    appointments, total_booked, waiting_count, today_date = get_todays_appointments(search)
    
    # Get upcoming appointments for wait time calculation (only future bookings within working hours)
    eastern = pytz.timezone('US/Eastern')
    current_time = datetime.now(eastern).time()
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today_date_str = datetime.now(eastern).strftime('%Y-%m-%d')
    query = "SELECT * FROM CustomerBookings WHERE DATE(BookingDate) = %s"
    params = [today_date_str]
    if search:
        query += " AND (FullName LIKE %s OR PhoneNumber LIKE %s OR Service_Type LIKE %s)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    query += " ORDER BY BookingTime ASC"
    cursor.execute(query, params)
    all_rows = cursor.fetchall()
    cursor.close()
    conn.close()
    
    all_appointments = []
    for r in all_rows:
        booking_time = datetime.strptime(str(r['BookingTime']), '%H:%M:%S').time()
        if SALON_OPEN <= booking_time <= SALON_CLOSE and booking_time >= current_time and r['Status'] != 'completed':
            r['BookingTimeStr'] = booking_time.strftime('%I:%M %p')
            all_appointments.append(r)
    
    staff_config = get_staff_config()
    avg_wait_minutes = calculate_estimated_wait(waiting_count, staff_config)
    special_bookings = [appt for appt in appointments if appt.get('BookingType') == 'special' and appt['Status'] != 'completed']
    
    # Calculate service-specific wait times using ALL appointments
    mens_haircut_wait = calculate_service_specific_wait(all_appointments, "Men's Haircut", staff_config)
    womens_threading_wait = calculate_service_specific_wait(all_appointments, "Women's Threading", staff_config)

    # Upcoming count = appointments with time >= now
    upcoming_count = len(appointments)

    return render_template(
        'admin.html',
        appointments=appointments,
        total_booked=total_booked,
        waiting_count=waiting_count,
        avg_wait_minutes=avg_wait_minutes,
        search=search,
        today_date=today_date,
        staff_config=staff_config,
        special_bookings=special_bookings,
        selected_tab=selected_tab,
        location=DEFAULT_LOCATION,
        mens_haircut_wait=mens_haircut_wait,
        womens_threading_wait=womens_threading_wait,
        upcoming_count=upcoming_count,
        mens_haircut_count=sum(1 for appt in all_appointments if appt['Service_Type'] == "Men's Haircut"),
        threading_count=sum(1 for appt in all_appointments if appt['Service_Type'] == "Threading"),
        other_services_count=len(all_appointments) - sum(1 for appt in all_appointments if appt['Service_Type'] == "Men's Haircut") - sum(1 for appt in all_appointments if appt['Service_Type'] == "Threading")
    )


# ------------------------
# Live Data API (for JS auto refresh)
# ------------------------
@app.route('/live_data')
def live_data():
    search = request.args.get('search', '').strip()
    appointments, total_booked, waiting_count, today_date = get_todays_appointments(search if search else '')
    
    # Get upcoming appointments for wait time calculation (only future bookings within working hours)
    eastern = pytz.timezone('US/Eastern')
    current_time = datetime.now(eastern).time()
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today_date_str = datetime.now(eastern).strftime('%Y-%m-%d')
    query = "SELECT * FROM CustomerBookings WHERE DATE(BookingDate) = %s ORDER BY BookingTime ASC"
    cursor.execute(query, (today_date_str,))
    all_rows = cursor.fetchall()
    cursor.close()
    conn.close()
    
    all_appointments = []
    for r in all_rows:
        booking_time = datetime.strptime(str(r['BookingTime']), '%H:%M:%S').time()
        if SALON_OPEN <= booking_time <= SALON_CLOSE and (search or booking_time >= current_time):
            r['BookingTimeStr'] = booking_time.strftime('%I:%M %p')
            r['IsPast'] = booking_time < current_time  # Mark past appointments
            all_appointments.append(r)
    
    staff_config = get_staff_config()
    avg_wait_minutes = calculate_estimated_wait(waiting_count, staff_config)

    cleaned_appointments = []
    special_bookings_data = []
    for appt in appointments:
        cleaned = {
            'BookingID': appt['BookingID'],
            'FullName': appt['FullName'],
            'PhoneNumber': appt.get('PhoneNumber', ''),
            'BookingTimeStr': appt['BookingTimeStr'],
            'Service_Type': appt['Service_Type'],
            'Status': appt['Status'],
            'ConfirmationNumber': appt['ConfirmationNumber'],
            'Location': appt.get('Location', DEFAULT_LOCATION),
            'BookingType': appt.get('BookingType', 'quick'),
            'StaffAssignment': appt.get('StaffAssignment', 'Any'),
            'IsPast': appt.get('IsPast', False)
        }
        cleaned_appointments.append(cleaned)
        if cleaned['BookingType'] == 'special':
            special_bookings_data.append(cleaned)

    # Calculate wait times using ALL appointments
    mens_haircut_wait = calculate_service_specific_wait(all_appointments, "Men's Haircut", staff_config)
    womens_threading_wait = calculate_service_specific_wait(all_appointments, "Women's Threading", staff_config)
    
    # Upcoming count = appointments with time >= now
    upcoming_count = len(appointments)
    
    # Count appointments by service (for internal metrics)
    mens_haircut_count = sum(1 for appt in all_appointments if appt['Service_Type'] == "Men's Haircut")
    threading_count = sum(1 for appt in all_appointments if appt['Service_Type'] == "Threading")
    other_services_count = len(all_appointments) - mens_haircut_count - threading_count

    return jsonify({
        'appointments': cleaned_appointments,
        'special_bookings': special_bookings_data,
        'total_booked': total_booked,
        'waiting_count': waiting_count,
        'avg_wait_minutes': avg_wait_minutes,
        'staff_config': staff_config,
        'mens_haircut_wait': mens_haircut_wait,
        'womens_threading_wait': womens_threading_wait,
        'upcoming_count': upcoming_count,
        'mens_haircut_count': mens_haircut_count,
        'threading_count': threading_count,
        'other_services_count': other_services_count
    })


# ------------------------
# AJAX Status Update (no reload)
# ------------------------
@app.route('/update_status_ajax/<int:booking_id>', methods=['POST'])
def update_status_ajax(booking_id):
    new_status = request.form.get('status')
    if not new_status:
        return jsonify({'success': False, 'error': 'Missing status'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE CustomerBookings SET Status = %s WHERE BookingID = %s", (new_status, booking_id))
    conn.commit()
    cursor.close()
    conn.close()

    return jsonify({'success': True})


@app.route('/save_staff_settings', methods=['POST'])
def save_staff_settings():
    men_count = request.form.get('men_count', type=int)
    women_count = request.form.get('women_count', type=int)

    if men_count is None or men_count < 1 or women_count is None or women_count < 1:
        return redirect(url_for('owner_dashboard', tab='settings'))

    init_staff_config()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO SalonStaffConfig (ServiceGroup, ResourceCount) VALUES (%s, %s) "
        "ON DUPLICATE KEY UPDATE ResourceCount = VALUES(ResourceCount)",
        ("Men's Haircut Barbers", men_count)
    )
    cursor.execute(
        "INSERT INTO SalonStaffConfig (ServiceGroup, ResourceCount) VALUES (%s, %s) "
        "ON DUPLICATE KEY UPDATE ResourceCount = VALUES(ResourceCount)",
        ("Women's Services Staff", women_count)
    )
    conn.commit()
    cursor.close()
    conn.close()

    return redirect(url_for('owner_dashboard', tab='settings'))


@app.route('/book_walkin', methods=['POST'])
def book_walkin():
    name = request.form.get('walkin_name')
    service = request.form.get('walkin_service')
    time_value = request.form.get('walkin_time')

    if not name or not service or not time_value:
        return redirect(url_for('owner_dashboard', tab='settings'))

    today_date = date.today().strftime('%Y-%m-%d')
    booking_time = f"{time_value}:00" if len(time_value) == 5 else time_value
    confirmation_number = datetime.now().strftime("%S%M%H%d%m%Y")[::-1]
    created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    status = 'walkin'
    location = DEFAULT_LOCATION

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO CustomerBookings (FullName, PhoneNumber, BookingDate, BookingTime, ConfirmationNumber, CreatedAt, Status, Location, Service_Type) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (name, '', today_date, booking_time, confirmation_number, created_at, status, location, service)
    )
    conn.commit()
    cursor.close()
    conn.close()

    return redirect(url_for('owner_dashboard', tab='settings'))


@app.route('/api/dashboard-data')
def dashboard_data():
    appointments, total_booked, waiting_count, today_date = get_todays_appointments()
    staff_config = get_staff_config()
    avg_wait_minutes = calculate_estimated_wait(waiting_count, staff_config)
    
    # Service-specific wait times
    mens_haircut_wait = calculate_service_specific_wait(appointments, "Men's Haircut", staff_config)
    womens_threading_wait = calculate_service_specific_wait(appointments, "Women's Threading", staff_config)

    cleaned_appointments = []
    for appt in appointments:
        cleaned_appointments.append({
            'BookingID': appt['BookingID'],
            'FullName': appt['FullName'],
            'BookingTimeStr': appt['BookingTimeStr'],
            'Service_Type': appt['Service_Type'],
            'Status': appt['Status'],
            'ConfirmationNumber': appt['ConfirmationNumber'],
            'Location': appt.get('Location', DEFAULT_LOCATION)
        })

    return jsonify({
        'total_booked': total_booked,
        'waiting_count': waiting_count,
        'avg_wait_minutes': avg_wait_minutes,
        'staff_config': staff_config,
        'appointments': cleaned_appointments,
        'mens_haircut_wait': mens_haircut_wait,
        'womens_threading_wait': womens_threading_wait
    })
 


if __name__ == '__main__':
    # 💡 You can change the port number if needed (e.g., 8080)
    app.run(debug=True, port=8000)
