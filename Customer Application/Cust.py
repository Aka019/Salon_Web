# Author: Sam Walnuts
# Purpose: Customer-facing booking and wait-time service for Moonlight Hair Salon
# Notes: Use environment variables for production credentials and avoid exposing debug details.
from flask import Flask, render_template, request, redirect, url_for, jsonify
from datetime import datetime
import mysql.connector
import pytz  # for timezone handling
import os

app = Flask(__name__)

# ---------- DATABASE CONFIG ----------
# Use environment variables to keep production credentials secure.
DEFAULT_LOCATION = 'Moonlight Hair Salon'
db_config = {
    'host': os.environ.get('DB_HOST', '127.0.0.1'),
    'port': int(os.environ.get('DB_PORT', 3306)),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', 'Testroot'),
    'database': os.environ.get('DB_NAME', 'PTH_Salon')
}

def get_db_connection():
    """Return a new MySQL connection using the configured credentials."""
    return mysql.connector.connect(**db_config)


SERVICE_WAIT_DURATIONS = {
    "Men's Haircut": (15, 15),
    "Threading": (10, 10)
}


def calculate_estimated_wait(count, staff_count, duration_min, duration_max=None):
    total_staff = max(1, staff_count)
    wait_min = round((count / total_staff) * duration_min)
    wait_max = round((count / total_staff) * (duration_max if duration_max is not None else duration_min))
    return max(0, wait_min), max(0, wait_max)


# ---------- DATABASE INITIALIZATION ----------
def init_customer_bookings_table():
    """Initialize the CustomerBookings and SalonStaffConfig tables if they don't exist."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        create_bookings_sql = (
            "CREATE TABLE IF NOT EXISTS CustomerBookings ("
            "BookingID INT AUTO_INCREMENT PRIMARY KEY,"
            "FullName VARCHAR(100) NOT NULL,"
            "PhoneNumber VARCHAR(15) NOT NULL,"
            "BookingDate DATE NOT NULL,"
            "BookingTime TIME NOT NULL,"
            "ConfirmationNumber VARCHAR(40) NOT NULL,"
            "CreatedAt DATETIME DEFAULT CURRENT_TIMESTAMP,"
            "Service_Type VARCHAR(100) NOT NULL,"
            "Status VARCHAR(100) NOT NULL DEFAULT 'Booked',"
            "Location VARCHAR(100) NOT NULL DEFAULT 'Moonlight Hair Salon',"
            "BookingType VARCHAR(50) NOT NULL DEFAULT 'quick',"
            "StaffAssignment VARCHAR(100),"
            "UNIQUE KEY UQ_CustomerBookings_Confirmation (ConfirmationNumber)"
            ")"
        )
        cursor.execute(create_bookings_sql)

        cursor.execute("SHOW COLUMNS FROM CustomerBookings LIKE 'BookingType'")
        if not cursor.fetchone():
            cursor.execute(
                "ALTER TABLE CustomerBookings ADD COLUMN BookingType VARCHAR(50) NOT NULL DEFAULT 'quick'"
            )

        cursor.execute("SHOW COLUMNS FROM CustomerBookings LIKE 'StaffAssignment'")
        if not cursor.fetchone():
            cursor.execute(
                "ALTER TABLE CustomerBookings ADD COLUMN StaffAssignment VARCHAR(100)"
            )

        create_staff_config_sql = (
            "CREATE TABLE IF NOT EXISTS SalonStaffConfig ("
            "ConfigID INT AUTO_INCREMENT PRIMARY KEY,"
            "ServiceGroup VARCHAR(100) NOT NULL,"
            "ResourceCount INT NOT NULL DEFAULT 1,"
            "UpdatedAt DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
            "UNIQUE KEY UQ_SalonStaffConfig_ServiceGroup (ServiceGroup)"
            ")"
        )
        cursor.execute(create_staff_config_sql)

        cursor.execute(
            "INSERT INTO SalonStaffConfig (ServiceGroup, ResourceCount) VALUES (%s, %s) "
            "ON DUPLICATE KEY UPDATE ResourceCount = VALUES(ResourceCount)",
            ("Men's Haircut Barbers", 3)
        )
        cursor.execute(
            "INSERT INTO SalonStaffConfig (ServiceGroup, ResourceCount) VALUES (%s, %s) "
            "ON DUPLICATE KEY UPDATE ResourceCount = VALUES(ResourceCount)",
            ("Women's Services Staff", 4)
        )

        # Normalize old location names to the current DEFAULT_LOCATION (migration)
        try:
            cursor.execute("UPDATE CustomerBookings SET Location = %s WHERE Location LIKE %s OR Location IS NULL OR Location = ''",
                           (DEFAULT_LOCATION, 'Perfect Threading%'))
        except Exception:
            # ignore if table doesn't exist or update fails for any reason
            pass

        conn.commit()
        cursor.close()
        conn.close()
        print("✓ Database tables initialized successfully")
    except mysql.connector.Error as err:
        print(f"✗ Database initialization error: {err}")


def normalize_time_string(time_str):
    try:
        return datetime.strptime(time_str, '%H:%M:%S').time()
    except ValueError:
        return datetime.strptime(time_str, '%H:%M').time()


def has_active_duplicate_booking(name, phone, location, booking_date=None, booking_time=None):
    """Return True if an active booking exists for the same name/phone/date/time."""
    conn = get_db_connection()
    cursor = conn.cursor()
    query = (
        "SELECT BookingTime FROM CustomerBookings "
        "WHERE FullName = %s AND PhoneNumber = %s AND Location = %s "
        "AND Status IN ('Booked', 'waiting', 'walkin', 'checkedin')"
    )
    params = [name, phone, location]
    if booking_date:
        query += " AND BookingDate = %s"
        params.append(booking_date)
    if booking_time:
        query += " AND BookingTime = %s"
        params.append(booking_time)
    cursor.execute(query, tuple(params))
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if not row:
        return False

    if booking_date and booking_time:
        est = pytz.timezone('US/Eastern')
        now_est = datetime.now(est)
        if booking_date == now_est.strftime('%Y-%m-%d'):
            existing_time = normalize_time_string(str(row[0]))
            if existing_time < now_est.time():
                return False

    return True


# Initialize database on app startup
init_customer_bookings_table()
# ---------- WAIT TIME & AVAILABILITY CALCULATION ----------
def get_wait_times_and_availability():
    """Calculate estimated wait times and available time slots based on current bookings."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get today's date and current time in Eastern timezone
        est = pytz.timezone('US/Eastern')
        now = datetime.now(est)
        today = now.strftime('%Y-%m-%d')
        # Use minute precision so bookings exactly on the current minute are included consistently.
        current_time_obj = now.replace(second=0, microsecond=0).time()
        
        # Salon hours - MUST MATCH Admin_app.py
        salon_open = datetime.strptime('10:00', '%H:%M').time()
        salon_close = datetime.strptime('23:30', '%H:%M').time()
        
        # Get staff configuration from the SalonStaffConfig table.
        cursor.execute("SELECT ServiceGroup, ResourceCount FROM SalonStaffConfig")
        staff_rows = cursor.fetchall()
        staff_config = {row['ServiceGroup']: row['ResourceCount'] for row in staff_rows}
        
        # Service durations use the same base wait formula as the admin dashboard.
        # This ensures customer-facing and admin wait estimates match for today's bookings.
        # Keep these values aligned with Admin_app.py service durations.
        service_durations = SERVICE_WAIT_DURATIONS

        # Staff counts
        mens_staff = staff_config.get("Men's Haircut Barbers", 3)
        womens_staff = staff_config.get("Women's Services Staff", 4)

        # Get all bookings for today - MUST FILTER BY SALON HOURS LIKE ADMIN APP
        cursor.execute("""
            SELECT BookingTime, Service_Type, COUNT(*) as count
            FROM CustomerBookings 
            WHERE DATE(BookingDate) = %s AND Status IN ('Booked', 'waiting', 'walkin', 'checkedin')
            GROUP BY BookingTime, Service_Type
        """, (today,))
        
        bookings_by_time = {}
        for row in cursor.fetchall():
            booking_time = datetime.strptime(str(row['BookingTime']), '%H:%M:%S').time()
            # FILTER TO SALON HOURS - matches admin app logic
            if not (salon_open <= booking_time <= salon_close):
                continue
                
            service = row['Service_Type']
            count = row['count']
            
            if booking_time not in bookings_by_time:
                bookings_by_time[booking_time] = {'mens': 0, 'threading': 0}
            
            if service == "Men's Haircut":
                bookings_by_time[booking_time]['mens'] += count
            elif service in ["Threading", "Women's Threading"]:
                # MUST MATCH ADMIN APP: count both "Threading" and "Women's Threading"
                bookings_by_time[booking_time]['threading'] += count
        
        cursor.close()
        conn.close()
        
        # Calculate wait times based on upcoming bookings only (from now onwards)
        total_mens_bookings = sum(counts['mens'] for t, counts in bookings_by_time.items() if t >= current_time_obj)
        total_threading_bookings = sum(counts['threading'] for t, counts in bookings_by_time.items() if t >= current_time_obj)
        
        mens_min, mens_max = service_durations["Men's Haircut"]
        thread_min, thread_max = service_durations["Threading"]

        mens_wait_min, mens_wait_max = calculate_estimated_wait(total_mens_bookings, mens_staff, mens_min, mens_max)
        threading_wait_min, threading_wait_max = calculate_estimated_wait(total_threading_bookings, womens_staff, thread_min, thread_max)

        available_slots = {}

        for hour in range(10, 24):  # 10:00 AM through 11:45 PM time slots
            for minute in [0, 15, 30, 45]:
                time_str = f"{hour:02d}:{minute:02d}:00"
                time_obj = datetime.strptime(f"{hour:02d}:{minute:02d}", "%H:%M").time()

                # Skip times outside salon hours or after closing (11:30 PM)
                if not (salon_open <= time_obj <= salon_close):
                    continue

                # Skip times in the past (before current time + 15 minutes)
                minutes_from_now = int((datetime.combine(now.date(), time_obj) - 
                                       datetime.combine(now.date(), current_time_obj)).total_seconds() / 60)

                if minutes_from_now < 15:
                    continue

                # Check how many bookings exist at this time
                time_bookings = bookings_by_time.get(time_str, {'mens': 0, 'threading': 0})

                # Determine availability
                mens_available = time_bookings['mens'] < mens_staff
                threading_available = time_bookings['threading'] < womens_staff

                available_slots[time_str] = {
                    'mens_available': mens_available,
                    'threading_available': threading_available,
                    'mens_booked': time_bookings['mens'],
                    'mens_capacity': mens_staff,
                    'threading_booked': time_bookings['threading'],
                    'threading_capacity': womens_staff
                }

        return {
            'mens_haircut_wait_min': max(0, mens_wait_min),
            'mens_haircut_wait_max': max(0, mens_wait_max),
            'threading_wait_min': max(0, threading_wait_min),
            'threading_wait_max': max(0, threading_wait_max),
            'available_slots': available_slots
        }
    except Exception as e:
        print(f"Error calculating wait times and availability: {e}")
        import traceback
        traceback.print_exc()
        return {
            'mens_haircut_wait_min': 0,
            'mens_haircut_wait_max': 0,
            'threading_wait_min': 0,
            'threading_wait_max': 0,
            'available_slots': {}
        }


# ---------- ROUTES ----------

@app.route('/')
def home():
    gallery_dir = os.path.join(app.root_path, 'static', 'Images', 'Ghallery')
    supported_extensions = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.avif')
    gallery_images = []
    if os.path.isdir(gallery_dir):
        for root, _, files in os.walk(gallery_dir):
            for file_name in files:
                if file_name.lower().endswith(supported_extensions):
                    relative_dir = os.path.relpath(root, os.path.join(app.root_path, 'static'))
                    gallery_images.append(os.path.join(relative_dir, file_name).replace('\\', '/'))
        gallery_images = sorted(gallery_images)
    return render_template('home.html', gallery_images=gallery_images)

@app.route('/salon')
def salon():
    return render_template('salon.html')

@app.route('/haircut')
def haircut():
    return render_template('haircut.html')

@app.route('/team')
def team():
    return render_template('team.html')

@app.route('/booking')
def booking():
    selected_service = request.args.get('service')
    allowed_services = {'mens', 'threading', 'special'}
    selected_service_key = selected_service if selected_service in allowed_services else None
    wait_data = get_wait_times_and_availability()
    
    # Get today's date and current time in Eastern timezone
    est = pytz.timezone('US/Eastern')
    today = datetime.now(est).strftime('%Y-%m-%d')
    current_time = datetime.now(est)
    
    return render_template(
        'booking.html', 
        location=DEFAULT_LOCATION, 
        selected_service_key=selected_service_key,
        wait_times=wait_data,
        today_date=today,
        current_hour=current_time.hour,
        current_minute=current_time.minute,
        available_slots=wait_data.get('available_slots', {})
    )

@app.route('/simpleform')
def simple_form():
    location = request.args.get('location') or DEFAULT_LOCATION
    return render_template('simpleform.html', location=location)


# ---------- BOOKING ROUTES ----------

@app.route('/book', methods=['POST'])
def book():
    name = request.form.get('name')
    phone = request.form.get('phone')
    date = request.form.get('date')
    time = request.form.get('time')
    location = request.form.get('location') or DEFAULT_LOCATION
    service_type = request.form.get('service_type')

    if not all([name, phone, date, time, location, service_type]):
        return "All fields are required!", 400

    if has_active_duplicate_booking(name, phone, location, date, time + ":00"):
        return "Your appointment is already booked for today at this time.", 409

    confirmation_number = datetime.now().strftime("%S%M%H%d%m%Y")[::-1]
    created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    status = 'Booked'

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        insert_query = """
            INSERT INTO CustomerBookings 
            (FullName, PhoneNumber, BookingDate, BookingTime, ConfirmationNumber, CreatedAt, Status, Location, Service_Type, BookingType, StaffAssignment)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(insert_query, (
            name, phone, date, time + ":00", confirmation_number,
            created_at, status, location, service_type, 'quick', None
        ))
        conn.commit()
        cursor.close()
        conn.close()
    except mysql.connector.Error as err:
        return f"Database error: {err}", 500

    return redirect(url_for('booking_confirmation', confirmation_number=confirmation_number))


@app.route('/book_simple', methods=['POST'])
def book_simple():
    name = request.form.get('name')
    phone = request.form.get('phone')
    location = request.form.get('location') or DEFAULT_LOCATION

    if not all([name, phone, location]):
        return "All fields are required!", 400

    # Use current Eastern Time
    est = pytz.timezone('US/Eastern')
    now_est = datetime.now(est)
    date = now_est.strftime('%Y-%m-%d')
    time = now_est.strftime('%H:%M:%S')

    if has_active_duplicate_booking(name, phone, location, date):
        return "A booking already exists with this name and phone number for today.", 409

    confirmation_number = now_est.strftime("%S%M%H%d%m%Y")[::-1]
    created_at = now_est.strftime('%Y-%m-%d %H:%M:%S')
    status = 'Booked'

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO CustomerBookings 
            (FullName, PhoneNumber, BookingDate, BookingTime, ConfirmationNumber, CreatedAt, Status, Location, Service_Type)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (name, phone, date, time, confirmation_number, created_at, status, location, 'Quick Booking'))
        conn.commit()
        cursor.close()
        conn.close()
    except mysql.connector.Error as err:
        return f"Database error: {err}", 500

    return redirect(url_for('booking_confirmation', confirmation_number=confirmation_number))


@app.route('/book_special', methods=['POST'])
def book_special():
    name = request.form.get('name')
    phone = request.form.get('phone')
    date = request.form.get('date')
    time = request.form.get('time')
    location = request.form.get('location') or DEFAULT_LOCATION
    service_type = request.form.get('service_type')
    staff_assignment = request.form.get('staff_assignment') or 'Any'

    if not all([name, phone, date, time, location, service_type]):
        return "All fields are required!", 400

    if has_active_duplicate_booking(name, phone, location, date, time + ":00"):
        return "Your appointment is already booked for today at this time.", 409

    confirmation_number = datetime.now().strftime("%S%M%H%d%m%Y")[::-1]
    created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    status = 'Booked'

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO CustomerBookings 
            (FullName, PhoneNumber, BookingDate, BookingTime, ConfirmationNumber, CreatedAt, Status, Location, Service_Type, BookingType, StaffAssignment)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (name, phone, date, time + ":00", confirmation_number, created_at, status, location, service_type, 'special', staff_assignment))
        conn.commit()
        cursor.close()
        conn.close()
    except mysql.connector.Error as err:
        return f"Database error: {err}", 500

    return redirect(url_for('booking_confirmation', confirmation_number=confirmation_number))


# ---------- ESTIMATED WAIT TIME ROUTE ----------


@app.route('/wait_time', methods=['POST'])
def wait_time():
    """AJAX route returning a live wait estimate for the selected service."""
    location = request.form.get('location') or DEFAULT_LOCATION
    date = request.form.get('date')
    service_key = request.form.get('service')

    est = pytz.timezone('US/Eastern')
    today_date_est = datetime.now(est).strftime('%Y-%m-%d')
    if not date:
        date = today_date_est

    try:
        now_est = datetime.now(est)
        target_date = datetime.strptime(date, '%Y-%m-%d').date()
        current_time_str = now_est.strftime('%H:%M:00') if target_date == now_est.date() else '00:00:00'

        # Map incoming service keys to service types and staff groups.
        # Keep these in sync with service naming used in the booking records.
        if service_key == 'mens':
            service_types = ["Men's Haircut"]
            staff_group = "Men's Haircut Barbers"
            dur_min, dur_max = SERVICE_WAIT_DURATIONS["Men's Haircut"]
        elif service_key == 'threading':
            service_types = ["Threading", "Women's Threading"]
            staff_group = "Women's Services Staff"
            dur_min, dur_max = SERVICE_WAIT_DURATIONS["Threading"]
        else:
            service_types = None
            staff_group = None
            dur_min, dur_max = SERVICE_WAIT_DURATIONS["Men's Haircut"]

        conn = get_db_connection()
        cursor = conn.cursor()

        if service_types:
            if len(service_types) == 1:
                query = (
                    "SELECT COUNT(*) FROM CustomerBookings "
                    "WHERE Location = %s AND BookingDate = %s "
                    "AND Status IN ('Booked','waiting','walkin','checkedin') "
                    "AND BookingTime >= %s AND BookingTime <= '23:30:00' "
                    "AND Service_Type = %s"
                )
                params = (location, date, current_time_str, service_types[0])
            else:
                query = (
                    "SELECT COUNT(*) FROM CustomerBookings "
                    "WHERE Location = %s AND BookingDate = %s "
                    "AND Status IN ('Booked','waiting','walkin','checkedin') "
                    "AND BookingTime >= %s AND BookingTime <= '23:30:00' "
                    "AND Service_Type IN (%s, %s)"
                )
                params = (location, date, current_time_str, service_types[0], service_types[1])
        else:
            query = (
                "SELECT COUNT(*) FROM CustomerBookings "
                "WHERE Location = %s AND BookingDate = %s "
                "AND Status IN ('Booked','waiting','walkin','checkedin') "
                "AND BookingTime >= %s AND BookingTime <= '23:30:00'"
            )
            params = (location, date, current_time_str)

        cursor.execute(query, params)
        count = cursor.fetchone()[0]
        cursor.close()
        conn.close()

        total_staff = 3
        if staff_group:
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT ResourceCount FROM SalonStaffConfig WHERE ServiceGroup = %s", (staff_group,))
                row = cursor.fetchone()
                cursor.close()
                conn.close()
                if row:
                    total_staff = max(1, row[0])
            except mysql.connector.Error:
                total_staff = 3
        else:
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT ResourceCount FROM SalonStaffConfig WHERE ServiceGroup = %s", ("Men's Haircut Barbers",))
                men_row = cursor.fetchone()
                cursor.execute("SELECT ResourceCount FROM SalonStaffConfig WHERE ServiceGroup = %s", ("Women's Services Staff",))
                women_row = cursor.fetchone()
                cursor.close()
                conn.close()
                if men_row and women_row:
                    total_staff = max(1, men_row[0] + women_row[0])
            except mysql.connector.Error:
                total_staff = 3

        estimated_min, estimated_max = calculate_estimated_wait(count, total_staff, dur_min, dur_max)

        # Debug details are only for local development. Remove or disable logging in production.
        app.logger.debug(
            'Wait API: service=%s date=%s location=%s current_time=%s count=%s total_staff=%s dur_min=%s dur_max=%s estimated_min=%s estimated_max=%s',
            service_key, date, location, current_time_str, count, total_staff, dur_min, dur_max, estimated_min, estimated_max
        )

        if target_date == now_est.date():
            open_time = now_est.replace(hour=10, minute=0, second=0, microsecond=0)
            close_time = now_est.replace(hour=23, minute=30, second=0, microsecond=0)
            if now_est < open_time or now_est > close_time:
                return jsonify({'wait_minutes': None, 'wait_time': 'Salon Closed', 'status': 'closed'}), 200

        return jsonify({
            'wait_minutes': estimated_min,
            'wait_minutes_min': estimated_min,
            'wait_minutes_max': estimated_max,
            'wait_time': f'{estimated_min} minutes',
            'status': 'ok'
        }), 200

    except mysql.connector.Error:
        return jsonify({'wait_minutes': None, 'wait_time': 'Error', 'status': 'error'}), 500


# ---------- CONFIRMATION ROUTE ----------
@app.route('/confirmation/<confirmation_number>')
def booking_confirmation(confirmation_number):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query = "SELECT * FROM CustomerBookings WHERE ConfirmationNumber = %s"
        cursor.execute(query, (confirmation_number,))
        booking = cursor.fetchone()
        cursor.close()
        conn.close()

        if not booking:
            return "Booking not found", 404

        return render_template('conf.html', booking=booking)

    except mysql.connector.Error as err:
        return f"Database error: {err}", 500




# ---------- RUN APP ----------
if __name__ == '__main__':
    app.run(debug=True, port=5000)
