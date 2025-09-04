
import secrets, requests
from sqlalchemy import text
from functools import wraps
from paystackapi.paystack import Paystack
from paystackapi.transaction import Transaction
from flask import render_template, flash, request, redirect, session, url_for,abort,jsonify
from flask_wtf.csrf import CSRFProtect
from packages import app
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from packages.models import db,Users,Music,Merchandise,Cart,Payment,Subscriber

from functools import wraps
from flask_bcrypt import Bcrypt

bcrypt = Bcrypt(app)

csrf = CSRFProtect(app)


app.config['SECRET_KEY'] = 'JjOxdZhqeSeded0zFoyBrdGgWBdnkxCho1s5_5L9pvY'

# Configuration
client_id = app.config['SPOTIFY_CLIENT_ID']
client_secret = app.config['SPOTIFY_CLIENT_SECRET']
redirect_uri = app.config['SPOTIFY_REDIRECT_URI']

from flask_mail import Mail, Message
import os,datetime
from datetime import datetime, timezone as UTC



app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', 'smtp.gmail.com') # e.g., 'smtp.gmail.com' for Gmail
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = os.environ.get('MAIL_USE_TLS', True)
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', 'oluwaseunoyediran641@gmail.com') # Your email
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', 'qvro znzc kkhc rhje') # Your email password/app password
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER', 'oluwaseunoyediran641@gmail.com') # Or your_email@example.com

mail = Mail(app)

from datetime import datetime
import pytz

@app.route('/subscribe/', methods=['POST'])
@csrf.exempt
def subscribe():
    email = request.form.get('email')
    if not email:
        flash('Email address is required.', 'danger')
        return redirect(url_for('hom'))

    existing_subscriber = Subscriber.query.filter_by(email=email).first()
    if existing_subscriber:
        if existing_subscriber.is_active:
          flash('Ahan you are one of us already na!.You will be updated when new gists come no worry  ', 'PRIMARY')
        else:
            existing_subscriber.is_active = True
            existing_subscriber.subscribed_on = datetime.now(pytz.utc)
            db.session.commit()
            flash('Welcome back! You have been re-subscribed.', 'success')
        return redirect(url_for('index'))

    new_subscriber = Subscriber(email=email, subscribed_on=datetime.now(pytz.utc))
    try:
        db.session.add(new_subscriber)
        db.session.commit()
        msg = Message(
            subject="Welcome to the Mecca Records Family!",
            recipients=[email],
            html=render_template('emails/welcome_newsletter.html', user_email=email,
                                 current_year=datetime.now().year)
        )
        mail.send(msg)
        flash('Thank you for subscribing! A welcome email has been sent to your inbox.', 'success')
    except Exception as e:
        db.session.rollback()
        print(f"Error subscribing or sending email: {e}")
        flash('There was an issue subscribing. Please try again later.', 'danger')
    return redirect(url_for('hom'))
    
def login_reguired(f):
    @wraps(f)
    def login_decorator(*args, **kwargs):
        allowed_routes = ['index', 'user_login', 'artist_login', 'user_register', 'register', 'login_google', 'callback', 'login_spotify']
        if request.endpoint in allowed_routes:
            return f(*args, **kwargs)
        user_id = session.get('username')
        artist_id = session.get('fullname')
        if user_id or artist_id:
            return f(*args, **kwargs)
        else:
            flash('You must be logged in to view this page', category='failed')
            if user_id is None and artist_id is None:
                return redirect('/login/')
            elif user_id is None:
                return redirect('/Login/')
            else:
                return redirect('/login/')
    return login_decorator

@app.errorhandler(404)
def notfound(error):
    return render_template('/User/pagenotfound_error.html'), 404

@app.errorhandler(500)
def error(error):
    return render_template('/User/500_error.html'), 500

@app.errorhandler(503)
def error50(error):
    return render_template('/User/503_error.html'), 503

@app.after_request
def after_request(response):
    response.headers['Cache-Control'] = 'no-cache,no-store,must-revalidate'
    return response



@app.route('/login/spotify/callback/')
def spotify_callback():
    code = request.args.get("code")
    if code:
        try:
            # Exchange the authorization code for an access token
            token_url = "https://accounts.spotify.com/api/token"
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
            data = {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": client_id,
                "client_secret": client_secret,
            }
            response = requests.post(token_url, headers=headers, data=data)
            response.raise_for_status()  # Raise an exception for bad status codes
            if 'access_token' in response.json():
                access_token = response.json()["access_token"]
                # Use the access token to fetch the user's Spotify profile information
                user_info_url = "https://api.spotify.com/v1/me"
                headers = {"Authorization": f"Bearer {access_token}"}
                user_response = requests.get(user_info_url, headers=headers)
                user_response.raise_for_status()  # Raise an exception for bad status codes
                user_data = user_response.json()
                # Save the user's Spotify ID and other information to the database
                user = Users.query.filter_by(spotify_id=user_data['id']).first()
                if not user:
                    existing_user = Users.query.filter_by(username=user_data.get('display_name', '')).first()
                    if existing_user:
                        flash('Username already exists')
                        return redirect(url_for('login_spotify'))
                    user = Users(username=user_data.get('display_name', ''), spotify_id=user_data['id'])
                    db.session.add(user)
                else:
                    user.spotify_id = user_data['id']
                db.session.commit()
                session['logged_in'] = True
                session['username'] = user.username
                session['user_id'] = user.id
                flash('Logged in successfully!')
                return redirect(url_for('index'))
            else:
                flash('Error logging in')
                return redirect(url_for('login_spotify'))
        except requests.exceptions.RequestException as e:
            flash('Error logging in')
            print(f"Error: {e}")
            return redirect(url_for('login_spotify'))
    else:
        flash('Error logging in')
        return redirect(url_for('login_spotify'))


@app.route('/index/')
def index():
    songs = Music.query.all()
    if 'user_id' in session:
        cart_count = Cart.query.filter_by(user_id=session['user_id']).count()
    else:
        cart_count = 0
    return render_template('User/mecca.html', songs=songs, cart_count=cart_count)

@app.route('/')
def hom():
    songs = Music.query.all()
    return render_template('User/mecca.html',songs=songs)

@app.route('/view_product/')
@login_reguired
def view_product():
    merchandise = Merchandise.query.all()
    if 'user_id' in session:
        cart_count = Cart.query.filter_by(user_id=session['user_id']).count()
    else:
        cart_count = 0
    if merchandise is None:
        abort(404)
    return render_template('User/view_product.html', merchandise=merchandise,cart_count=cart_count)

@app.route('/product/')
@login_reguired
def product():
    merchandise = Merchandise.query.all()
    if 'user_id' in session:
        cart_count = Cart.query.filter_by(user_id=session['user_id']).count()
    else:
        cart_count = 0
    return render_template('User/product.html', merchandise=merchandise, cart_count=cart_count)

@app.route('/about/')
def about():
    team_members = [
        {'name': 'John Doe', 'position': 'Founder & CEO', 'image': 'album1.jpg'},
        {'name': 'Jane Smith', 'position': 'Marketing Manager', 'image': 'album2.jpg'},
        {'name': 'Bob Johnson', 'position': 'Artist Relations', 'image': 'album3.jpg'}
    ]
    return render_template('User/about.html', team_members=team_members)

@app.route('/add_to_cart/<int:merchandise_id>/')
def add_to_cart(merchandise_id):
    # Get the product details
    product = Merchandise.query.get(merchandise_id)

    if product is None:
        flash('Product not found', category='error')
        return redirect(url_for('view_product'))
    if 'user_id' in session:
        cart_count = Cart.query.filter_by(user_id=session['user_id']).count()
    else:
        cart_count = 0

    if 'user_id' in session:
        # Check if the product is already in the cart
        cart_item = Cart.query.filter_by(user_id=session['user_id'], merchandise_id=merchandise_id).first()
        if cart_item:
            # If the product is already in the cart, increment the quantity
            cart_item.quantity += 1
            db.session.commit()
        else:
            # If the product is not in the cart, add it
            cart_item = Cart(user_id=session['user_id'], merchandise_id=merchandise_id, quantity=1)
            db.session.add(cart_item)
            db.session.commit()
        flash('Product added to cart', category='success')
    else:
        flash('You must be logged in to add products to cart', category='error')
        return redirect(url_for('login'))
    return render_template('User/view_product.html', merchandise=Merchandise.query.all(),cart_count=cart_count)



@app.route('/cart/', methods=['GET', 'POST'])
def cart():
   
    if 'user_id' not in session:
        flash('You need to log in to see your cart.', category='error')
        return redirect(url_for('login')) 

   
    cart_items = Cart.query.filter_by(user_id=session['user_id']).all()

  
    if request.method == 'POST':
      
        if request.is_json:
            data = request.get_json()
            merchandise_id = data.get('merchandise_id')
            quantity = data.get('quantity')
            size = data.get('size')
        else:
            # Fallback for non-AJAX form submission, though less common for updates
            merchandise_id = request.form.get('merchandise_id')
            quantity = request.form.get('quantity')
            size = request.form.get('size')

      
        cart_item = Cart.query.filter_by(
            user_id=session['user_id'],
            merchandise_id=merchandise_id
        ).first()

        # Handle case where item isn't found in cart (e.g., race condition, invalid ID)
        if not cart_item:
            if request.is_json:
                return jsonify({'success': False, 'message': 'Item not found in your cart.'}), 404
            flash('Item not found in your cart.', category='error')
            return redirect(url_for('cart'))

        # Validate and convert quantity
        try:
            quantity = int(quantity)
            if quantity < 0: # Prevent negative quantities
                raise ValueError("Quantity cannot be negative.")
        except (ValueError, TypeError):
            if request.is_json:
                return jsonify({'success': False, 'message': 'Invalid quantity. Please use a whole number.'}), 400
            flash('Invalid quantity. Please enter a positive whole number.', category='error')
            return redirect(url_for('cart'))

        # Update or delete the cart item based on the new quantity
        if quantity == 0:
            db.session.delete(cart_item)
            message = 'Item removed from cart.'
        else:
            cart_item.quantity = quantity
            cart_item.size = size # Update the size as well
            db.session.add(cart_item) # Re-add for update tracking (optional but clear)
            message = 'Cart updated successfully.'

        db.session.commit() # Commit changes to the database

        # Re-fetch cart items to get the most current state after the update/deletion
        cart_items = Cart.query.filter_by(user_id=session['user_id']).all()

        # Recalculate cart total price based on the updated `cart_items` list
        cart_total_price = 0.0
        for item in cart_items:
            # Ensure safe access to attributes before multiplication
            item_price = float(getattr(item.merchandise, 'price', 0.0))
            item_quantity = int(getattr(item, 'quantity', 0))
            cart_total_price += (item_price * item_quantity)
            session['total_amount'] = cart_total_price 

        # Return JSON response for AJAX requests
        if request.is_json:
            return jsonify({
                'success': True,
                'cart_total_price': cart_total_price,
                'items_count': len(cart_items),
                'message': message # Return the flash message for client-side display
            })
        else:
            # For non-AJAX POSTs, flash message and redirect back to cart
            flash(message, category='success')
            return redirect(url_for('cart'))

 
    cart_total_price = 0.0
    for item in cart_items:
        # Safely calculate total for each item
        item_price = float(getattr(item.merchandise, 'price', 0.0))
        item_quantity = int(getattr(item, 'quantity', 0))
        cart_total_price += (item_price * item_quantity)

   
    return render_template('User/cart.html', cart_items=cart_items, cart_total_price=cart_total_price)





import uuid

paystack = Paystack(secret_key='sk_test_2450abae1d9cdb3e8ca461a89e6a5d8892578db6')



@app.route('/checkout/', methods=['GET', 'POST'])
def checkout():
    try:
        # Get the cart items
        cart_items = Cart.query.filter_by(user_id=session['user_id']).all()

        if not cart_items:
            flash('Your cart is empty', category='error')
            return redirect(url_for('cart'))

        # Calculate the total amount
        total_amount = 0.0
        for item in cart_items:
            item_price = float(getattr(item.merchandise, 'price', 0.0))
            item_quantity = int(getattr(item, 'quantity', 0))
            total_amount += (item_price * item_quantity)

        # Store the total amount in the session
        session['total_amount'] = total_amount

        # Get the user's email
        user_email = session.get('user_email')

        if user_email is None:
            flash('Please login to proceed with payment', category='error')
            return redirect(url_for('login'))

        # Initialize a Paystack payment transaction
        response = Transaction.initialize(
            reference=str(uuid.uuid4()),
            amount=int(float(total_amount) * 100),  # Convert to kobo
            email=user_email,
            callback_url=url_for('payment_callback', _external=True)
        )

        if response['status']:
            # Save the payment details to the session
            session['payment_reference'] = response['data']['reference']

            # Redirect the user to the Paystack payment page
            return redirect(response['data']['authorization_url'])
        else:
            print("Paystack error:", response)
            flash('Error occurred while initializing payment', category='error')
            return redirect(url_for('cart'))
    except Exception as e:
        print("Error occurred:", e)
        flash('An error occurred', category='error')
        return redirect(url_for('cart'))
    
@app.route('/payment/success/')
def payment_success():
    return render_template('User/payment_success.html')    
    
@app.route('/remove_from_cart/<int:merchandise_id>/')
def remove_from_cart(merchandise_id):
    cart_item = Cart.query.filter_by(user_id=session['user_id'], merchandise_id=merchandise_id).first()
    if cart_item:
        db.session.delete(cart_item)
        db.session.commit()
        flash('Item removed from cart', category='success')
    else:
        flash('Item not found in cart', category='error ')
    return redirect(url_for('cart'))
    


@app.route('/payment/callback/', methods=['GET', 'POST'])
def payment_callback():
    # Get the payment reference from the session
    reference = session.get('payment_reference')

    # Verify the payment transaction
    response = Transaction.verify(reference=reference)

    # Update the payment status in the database
    if response['data']['status'] == 'success':
        amount = session.get('total_amount')
        if amount is None:
            # Handle the case where total_amount is None
            flash('Error occurred while processing payment', category='error')
            return redirect(url_for('cart'))

        payment = Payment(
            user_id=session.get('user_id'),
            amount=amount,
            payment_method='Paystack',
            status='success'
        )
        payment.save_to_db()

        # Clear the cart
        Cart.query.filter_by(user_id=session.get('user_id')).delete()
        db.session.commit()

        # Clear session variables
        session.pop('total_amount', None)

        return redirect('/payment/success/')
    else:
        return redirect(url_for('payment_failure'))
@app.route('/login/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = Users.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session['logged_in'] = True
            session['username'] = user.username
            session['user_id'] = user.id
            session['user_email'] = user.email  # Store the user's email in the session
            flash('Logged in successfully!', category='success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', category='error')
    return render_template('User/login.html')

@app.route('/signup/', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if password != confirm_password:
            flash('Passwords do not match', category='error')
        elif Users.query.filter_by(username=username).first():
            flash('Username already exists', category='error')
        elif Users.query.filter_by(email=email).first():
            flash('Email already exists,Signup again', category='error')
        else:
            new_user = Users(username=username, email=email, password=generate_password_hash(password))
            db.session.add(new_user)
            db.session.commit()
            flash('Account created successfully!', category='success')
            return redirect(url_for('login'))
    return render_template('User/login.html')


@app.route('/login/spotify/')
def login_spotify():
    scope = "user-read-email"
    auth_url = f"https://accounts.spotify.com/authorize?client_id={client_id}&response_type=code&redirect_uri={redirect_uri}&scope={scope}"
    return redirect(auth_url)

@app.route('/logout/')
def logout():
    session.pop('logged_in', None)
    session.pop('user_id', None)
    session.pop('username', None)
    flash('Logged out successfully!', category='success')
    return redirect(url_for('index'))





