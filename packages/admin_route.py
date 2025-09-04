
import secrets
from functools import wraps
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename
from flask_wtf.csrf import CSRFProtect
from flask import render_template, flash, request, redirect, session, url_for
from packages import app
from flask_bcrypt import Bcrypt
from packages.admin_forms import SongForm,DpForm, AdminLogin
from werkzeug.security import check_password_hash, generate_password_hash
from instance import config
from packages.models import Music, Merchandise,db

csrf = CSRFProtect()
csrf.init_app(app)
bcrypt = Bcrypt(app)

import os
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'images')
image_dir = app.config['UPLOAD_FOLDER']
if not os.path.exists(image_dir):
    os.makedirs(image_dir)



admin_credentials = {
    'username': 'Admin',
    'password': generate_password_hash('Admin')
}

@app.after_request
def after_request(response):
    response.headers['Cache-Control'] = 'no-cache', 'no-store', 'must-revalidate'
    return response

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('username') is None:
            flash('You must be logged in to view this page', category= 'error')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/admin/login/', methods=['GET', 'POST'])
def admin_login():
    form = AdminLogin()
    if form.validate_on_submit():
        if form.username.data == admin_credentials['username'] and check_password_hash(admin_credentials['password'], form.password.data):
            session['username'] = form.username.data
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid username or password',category=  'error')
    return render_template('Admin/admin_login.html', form=form)




@app.route('/admin/song/<int:song_id>/edit/', methods=['POST'])
def admin_edit_song(song_id):
    song = Music.query.get(song_id)
    if song:
        form = SongForm()
        if form.validate_on_submit():
            song.title = form.title.data
            song.artist = form.artist.data
            song.genre = form.genre.data
            song.stream_url = form.stream_url.data
            if form.album.data:
                album_file = form.album.data
                filename = secure_filename(album_file.filename)
                album_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                song.album = filename
            db.session.commit()
            flash('Song updated successfully', category= 'success')
        else:
            flash('Invalid form data',category=  'error')
    else:
        flash('Song not found',category=  'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/song/<int:song_id>/delete/')
def admin_delete_song(song_id):
    song = Music.query.get(song_id)
    if song:
        db.session.delete(song)
        db.session.commit()
        flash('Song deleted successfully', 'error')
    else:
        flash('Song not found',category=  'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/merchandise/<int:merchandise_id>/edit/', methods=['GET', 'POST'])
@admin_required
def edit_merchandise(merchandise_id):
    merchandise = Merchandise.query.get(merchandise_id)
    form = DpForm(obj=merchandise)
    if form.validate_on_submit():
        merchandise.name = form.name.data
        merchandise.price = form.price.data
        if form.image.data:
            image_file = form.image.data
            filename = secure_filename(image_file.filename)
            image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            merchandise.image = filename
        db.session.commit()
        flash('Merchandise updated successfully', category='success')
        return redirect(url_for('admin_dashboard'))
    else:
        flash('Error adding merchandise or price should not be 0', category='error')
    return render_template('Admin/edit_merchandise.html', form=form, merchandise=merchandise)

@app.route('/admin/merchandise/<int:merchandise_id>/delete/')
@admin_required
def delete_merchandise(merchandise_id):
    merchandise = Merchandise.query.get(merchandise_id)
    if merchandise:
        db.session.delete(merchandise)
        db.session.commit()
        flash('Merchandise deleted successfully', category='success')
    else:
        flash('Merchandise not found', category='error')
    return redirect(url_for('admin_dashboard'))


import os

@app.route('/admin/dashboard/', methods=['GET', 'POST'])
@admin_required
def admin_dashboard():
    song_form = SongForm()
    merchandise_form = DpForm()
    image_dir = app.config['UPLOAD_FOLDER']
    if not os.path.exists(image_dir):
        os.makedirs(image_dir)
    if song_form.validate_on_submit() and song_form.submit_song.data:
        filename = secure_filename(song_form.album.data.filename)
        song_form.album.data.save(os.path.join(image_dir, filename))
        music = Music(title=song_form.title.data, artist=song_form.artist.data, stream_url=song_form.stream_url.data, album=filename, genre=song_form.genre.data)
        try:
            db.session.add(music)
            db.session.commit()
            flash('Song added successfully, edit the song to confirm the image', category='success')
        except Exception as e:
            flash(f'Error adding song: {str(e)}', category='error')
            db.session.rollback()
    if merchandise_form.validate_on_submit() and merchandise_form.submit_merchandise.data:
        try:
            image_file = merchandise_form.image.data
            filename = secure_filename(image_file.filename)
            image_file.save(os.path.join(image_dir, filename))
            merchandise = Merchandise(name=merchandise_form.name.data, price=merchandise_form.price.data, image=filename)
            merchandise.save_to_db()
            flash('Merchandise added successfully', category='success')
        except Exception as e:
            flash(f'Error adding merchandise: {str(e)}', category='error')
            print(f'Error adding merchandise: {str(e)}')
    songs = Music.query.all()
    merchandise = Merchandise.query.all()
    return render_template('Admin/admin_dash.html', song_form=song_form, merchandise_form=merchandise_form, songs=songs, merchandise=merchandise)

@app.route('/admin/logout/')
def admin_logout():
    session.pop('username', None)
    return redirect(url_for('admin_login'))

