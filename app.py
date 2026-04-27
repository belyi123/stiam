from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = 'prank_key_123'
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv("SQLALCHEMY_DATABASE_URI")

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'



class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(50), nullable=False)
    balance = db.Column(db.Integer, default=0)


class Game(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    genre = db.Column(db.String(50))
    price = db.Column(db.Integer)


class Cart(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    game_id = db.Column(db.Integer)


class Purchase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    game_id = db.Column(db.Integer, db.ForeignKey('game.id'))


class Achievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    name = db.Column(db.String(100))
    icon = db.Column(db.String(10))


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# --- МАРШРУТИ ---
@app.route('/')
def home():
    search = request.args.get('search')
    if search:
        games = Game.query.filter(Game.name.ilike(f'%{search}%')).all()
    else:
        games = Game.query.all()
    return render_template('index.html', games=games)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user:
            flash("Цей логін вже зайнятий!")
            return redirect(url_for('register'))
        db.session.add(User(username=request.form['username'], password=request.form['password']))
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username'], password=request.form['password']).first()
        if user:
            login_user(user)
            return redirect(url_for('home'))
        flash("Невірний логін або пароль!")
        return redirect(url_for('login'))
    return render_template('login.html')


@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('home'))


@app.route('/add/<int:game_id>')
@login_required
def add_to_cart(game_id):
    in_cart = Cart.query.filter_by(user_id=current_user.id, game_id=game_id).first()
    owned = Purchase.query.filter_by(user_id=current_user.id, game_id=game_id).first()
    if not in_cart and not owned:
        db.session.add(Cart(user_id=current_user.id, game_id=game_id))
        db.session.commit()
    return redirect(url_for('cart'))


@app.route('/remove/<int:game_id>')
@login_required
def remove_from_cart(game_id):
    item = Cart.query.filter_by(user_id=current_user.id, game_id=game_id).first()
    if item:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for('cart'))


@app.route('/cart')
@login_required
def cart():
    items = Cart.query.filter_by(user_id=current_user.id).all()
    games = [Game.query.get(i.game_id) for i in items]
    total = sum(g.price for g in games)
    return render_template('cart.html', games=games, total=total)


@app.route('/deposit', methods=['GET', 'POST'])
@login_required
def deposit():
    if request.method == 'POST':
        current_user.balance += int(request.form.get('amount', 0))
        db.session.commit()
        return redirect(url_for('home'))
    return render_template('deposit.html')


@app.route('/buy_all')
@login_required
def buy_all():
    items = Cart.query.filter_by(user_id=current_user.id).all()
    if not items: return redirect(url_for('cart'))
    total = sum(Game.query.get(i.game_id).price for i in items)

    if current_user.balance >= total:
        for item in items:
            if not Purchase.query.filter_by(user_id=current_user.id, game_id=item.game_id).first():
                db.session.add(Purchase(user_id=current_user.id, game_id=item.game_id))
            db.session.delete(item)
        current_user.balance -= total
        db.session.commit()

        # Логіка ачівок
        count = Purchase.query.filter_by(user_id=current_user.id).count()

        def add_ach(name, icon):
            if not Achievement.query.filter_by(user_id=current_user.id, name=name).first():
                db.session.add(Achievement(user_id=current_user.id, name=name, icon=icon))
                flash(f"🏆 Ачівка: {name}!")

        if count >= 1: add_ach("Перша кров", "🎮")
        if count >= 5: add_ach("Геймер", "🕹️")
        if count >= 10: add_ach("Колекціонер", "📦")
        db.session.commit()

        return redirect(url_for('library'))

    flash("Недостатньо коштів на балансі!")
    return redirect(url_for('cart'))


@app.route('/library')
@login_required
def library():
    p = Purchase.query.filter_by(user_id=current_user.id).all()
    ach = Achievement.query.filter_by(user_id=current_user.id).all()
    return render_template('library.html', games=[Game.query.get(i.game_id) for i in p], achievements=ach)


@app.route('/library/delete/<int:game_id>')
@login_required
def delete_from_library(game_id):
    purchase = Purchase.query.filter_by(user_id=current_user.id, game_id=game_id).first()
    if purchase:
        db.session.delete(purchase)
        db.session.commit()
    return redirect(url_for('library'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)