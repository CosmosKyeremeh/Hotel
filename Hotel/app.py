import random
import qrcode
import io
import base64
from flask import Flask, render_template, request, redirect, url_for, session, flash
from datetime import datetime
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from wtforms import StringField, PasswordField, SubmitField, SelectField
from wtforms.validators import DataRequired, Email, Length
from flask_pymongo import PyMongo
from werkzeug.security import generate_password_hash, check_password_hash
from bson.objectid import ObjectId
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'
app.config['WTF_CSRF_ENABLED'] = False  # disables CSRF globally
app.config["MONGO_URI"] = "mongodb://localhost:27017/Hotel_managmentdb"

# Initialize PyMongo
mongo = PyMongo(app)
booking_collection = mongo.db.bookings


# Now define the collection
booking = mongo.db.bookings  # ✅ Access collection from the connected database
# booking_collection = db["bookings"]

# CSRF Protection (if still needed for other forms)
csrf = CSRFProtect(app)
staff_collection = mongo.db.staff  # This assumes you have a 'staff' collection in your DB

login_manager = LoginManager(app)
login_manager.login_view = 'login'

# -------------------- User Class --------------------
class User(UserMixin):
    def __init__(self, user_data):
        self.id = str(user_data['_id'])
        self.username = user_data['username']
        self.email = user_data['email']
        self.role = user_data['role']

# -------------------- Forms --------------------
class RegisterForm(FlaskForm):
    full_name = StringField('Full Name', validators=[DataRequired()])
    username = StringField('Username', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    role = SelectField('Role', choices=[('customer', 'Customer'), ('worker', 'Worker')])
    submit = SubmitField('Register')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

# -------------------- User Loader --------------------
@login_manager.user_loader
def load_user(user_id):
    user_data = mongo.db.users.find_one({'_id': ObjectId(user_id)})
    if user_data:
        return User(user_data)
    return None

# -------------------- Routes --------------------
@app.before_request
def create_admin():
    if not mongo.db.users.find_one({'role': 'admin'}):
        hashed_pw = generate_password_hash('admin123')
        mongo.db.users.insert_one({
            'username': 'admin',
            'email': 'admin@hotel.com',
            'password': hashed_pw,
            'role': 'admin'
        })

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if mongo.db.users.find_one({'email': form.email.data}):
            flash('Email already registered!')
            return redirect(url_for('register'))
        hashed_pw = generate_password_hash(form.password.data)
        mongo.db.users.insert_one({
            'full_name': form.full_name.data,
            'username': form.username.data,
            'email': form.email.data,
            'password': hashed_pw,
            'role': form.role.data
        })
        flash('Registration successful! Please login.')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        print(f"Form validated for email: {form.email.data}")
        user_data = mongo.db.users.find_one({'email': form.email.data})
        if user_data:
            print(f"User found: {user_data['username']}")
            if check_password_hash(user_data['password'], form.password.data):
                print("Password valid, logging in...")
                user = User(user_data)
                login_user(user)
                session['user_id'] = str(user.id)  # Assuming `user.id` is MongoDB _id

                print(f"User {user.username} logged in with role {user.role}")
                if user.role == 'admin':
                    return redirect(url_for('admin_dashboard'))
                elif user.role == 'worker':
                    return redirect(url_for('worker_dashboard'))
                else:
                    return redirect(url_for('customer_dashboard'))
            else:
                print("Password invalid")
        else:
            print("User not found")
        flash("Invalid credentials.")
    else:
        print("Form not validated")
        print(form.errors)  # This will show validation errors in the console
    return render_template('login.html', form=form)




@app.route('/restaurant')
def restaurant():
    return render_template('restaurant.html')

@app.route('/gym')
def gym():
    return render_template('gym.html')

@app.route('/bar')
def bar():
    return render_template('bar.html')

@app.route('/gallery')
def gallery():
    return render_template('gallery.html')

@app.route('/customer/dashboard')
@login_required
def customer_dashboard():
    print(f"Accessing customer dashboard: user={current_user.username}, role={current_user.role}")
    if current_user.role != 'customer':
        return "Unauthorized", 403
    return render_template('customer_dashboard.html', username=current_user.username)


@app.route('/book/<room_type>', methods=['GET', 'POST'])
def book(room_type):
    if request.method == 'POST':
        data = {
            "name": request.form['name'],
            "email": request.form['email'],
            "phone": request.form['phone'],
            "checkin": request.form['checkin'],
            "checkout": request.form['checkout'],
            "room_type": room_type,
            "status": "Pending"
        }

        # ✅ Add this line to save and capture the booking
        result = booking_collection.insert_one(data)

        # ✅ Then redirect to payment with booking ID
        return redirect(url_for('payment', booking_id=str(result.inserted_id)))

    return render_template('book.html', room_type=room_type)


@app.route('/my_bookings')
@login_required
def my_bookings():
    if 'user_id' not in session:
        flash("Please log in to view your bookings.", "danger")
        return redirect(url_for('login'))

    user_id = session['user_id']
    bookings = booking.find({'user_id': user_id})
    return render_template('my_bookings.html', bookings=bookings)



@app.route('/cancel-booking/<booking_id>')
@login_required
def cancel_booking(booking_id):
    booking.update_one({'_id': ObjectId(booking_id)}, {'$set': {'status': 'Cancelled'}})
    flash("Booking cancelled successfully!", "success")
    return redirect(url_for('my_bookings'))


@app.route('/rooms')
def rooms():
    # your code here
    return render_template('rooms.html')





@app.route('/')
def index():
    return render_template('index.html', username="Guest")  # Replace with your actual logic

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# -------------------- Dashboards --------------------
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        return "Unauthorized", 403
    return render_template('admin/dashboard.html', username=current_user.username)

@app.route('/worker/dashboard')
@login_required
def worker_dashboard():
    if current_user.role != 'worker':
        return "Unauthorized", 403
    return f"<h2>Worker Dashboard</h2><p>Welcome, {current_user.username}!</p>"


# Collection for rooms
rooms_collection = mongo.db.rooms

# -------------------- Room Management Routes --------------------

@app.route('/admin/rooms')
@login_required
def admin_rooms_list():
    if current_user.role != 'admin':
        return "Unauthorized", 403
    rooms = list(rooms_collection.find())
    return render_template('admin/rooms_list.html', rooms=rooms)

@app.route('/admin/rooms/add', methods=['GET', 'POST'])
@login_required
def admin_add_room():
    if current_user.role != 'admin':
        return "Unauthorized", 403

    if request.method == 'POST':
        room_data = {
            'room_number': request.form.get('room_number'),
            'room_type': request.form.get('room_type'),
            'price': float(request.form.get('price', 0)),
            'status': request.form.get('status'),
            # Add this only if it exists in your form:
            'description': request.form.get('description', '')
        }
        rooms_collection.insert_one(room_data)
        flash('Room added successfully!', 'success')
        return redirect(url_for('admin_rooms_list'))  # redirect to avoid duplicate posts

    return render_template('admin/add_room.html')

@app.route('/admin/rooms/edit/<room_id>', methods=['GET', 'POST'])
@login_required
def admin_edit_room(room_id):
    if current_user.role != 'admin':
        return "Unauthorized", 403
    room = rooms_collection.find_one({'_id': ObjectId(room_id)})
    if not room:
        flash('Room not found', 'danger')
        return redirect(url_for('admin_rooms_list'))
    if request.method == 'POST':
        updated_data = {
            'room_number': request.form['room_number'],
            'room_type': request.form['room_type'],
            'price': float(request.form['price']),
            'status': request.form['status'],
            'description': request.form['description']
        }
        rooms_collection.update_one({'_id': ObjectId(room_id)}, {'$set': updated_data})
        flash('Room updated successfully!', 'success')
        return redirect(url_for('admin_rooms_list'))
    return render_template('admin_edit_room.html', room=room)

@app.route('/admin/rooms/delete/<room_id>', methods=['POST'])
@login_required
def admin_delete_room(room_id):
    if current_user.role != 'admin':
        return "Unauthorized", 403
    rooms_collection.delete_one({'_id': ObjectId(room_id)})
    flash('Room deleted successfully!', 'info')
    return redirect(url_for('admin_rooms_list'))

@app.route('/admin/reports')
@login_required
def view_reports():
    # You can prepare and send revenue data to the template here
    return render_template('admin/reports.html')

@app.route('/admin/staff')
def admin_staff_list():
    # your logic here (e.g., fetch staff from database)
    staff = staff_collection.find()  # example

    return render_template('admin_staff_list.html', staff=staff)


@app.route("/payment/<booking_id>", methods=["GET", "POST"])
def payment(booking_id):
    booking = booking_collection.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        return "Booking not found", 404

    nights = (datetime.strptime(booking["checkout"], "%Y-%m-%d") - datetime.strptime(booking["checkin"], "%Y-%m-%d")).days
    price_per_night = 200  # adjust based on room type if needed
    total = price_per_night * nights

    if request.method == "POST":
        method = request.form.get("payment_method")
        # Update payment method in DB
        booking_collection.update_one(
            {"_id": ObjectId(booking_id)},
            {"$set": {"payment_method": method, "status": "Paid"}}
        )
        return redirect(url_for("receipt", booking_id=booking_id))

    return render_template("payment.html", booking=booking, total=total)





@app.route("/receipt/<booking_id>")
def receipt(booking_id):
    booking = booking_collection.find_one({"_id": ObjectId(booking_id)})
    if not booking:
        return "Booking not found", 404

    nights = (datetime.strptime(booking["checkout"], "%Y-%m-%d") - datetime.strptime(booking["checkin"], "%Y-%m-%d")).days
    price_per_night = 200
    subtotal = price_per_night * nights
    tax = round(subtotal * 0.10, 2)
    total = subtotal + tax
    receipt_id = f"GVH{random.randint(100000,999999)}"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Generate QR Code content
    qr_data = f"Receipt No: {receipt_id}\nName: {booking['name']}\nAmount: ${total}\nDate: {timestamp}"
    qr = qrcode.make(qr_data)
    buffer = io.BytesIO()
    qr.save(buffer, format='PNG')
    qr_image = base64.b64encode(buffer.getvalue()).decode()

    return render_template("receipt.html",
        booking=booking,
        nights=nights,
        price_per_night=price_per_night,
        subtotal=subtotal,
        tax=tax,
        total=total,
        receipt_id=receipt_id,
        timestamp=timestamp,
        room_number=random.randint(100, 999),
        payment_method=booking.get("payment_method", "Cash"),
        qr_image=qr_image
    )





# -------------------- Run --------------------
if __name__ == '__main__':
    app.run(debug=True) 