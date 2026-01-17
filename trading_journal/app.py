from flask import Flask, render_template, redirect, url_for, request, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import sys
from pathlib import Path
import secrets
import sqlite3

app = Flask(__name__, 
            static_folder='static',
            static_url_path='',
            template_folder='templates')

app.secret_key = secrets.token_hex(32)

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"

if not os.path.exists(INSTANCE_DIR):
    os.makedirs(INSTANCE_DIR)

DB_PATH = INSTANCE_DIR / "trade.db"
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Configuration
EXCHANGE_RATE = 1500  # 1 USD = ₦1,500

# Pip values for different FX pairs (per standard lot)
PIP_VALUES = {
    'EUR/USD': 10, 'GBP/USD': 10, 'USD/JPY': 9, 'USD/CHF': 10,
    'AUD/USD': 10, 'USD/CAD': 10, 'NZD/USD': 10,
    'EUR/GBP': 10, 'EUR/JPY': 9, 'EUR/CHF': 10, 'GBP/JPY': 9,
    'GBP/CHF': 10, 'GBP/AUD': 10, 'GBP/CAD': 10, 'GBP/NZD': 10,
    'AUD/JPY': 9, 'AUD/CAD': 10, 'AUD/NZD': 10, 'CAD/JPY': 9,
    'CHF/JPY': 9, 'EUR/AUD': 10, 'EUR/CAD': 10, 'EUR/NZD': 10,
    'USD/SGD': 10, 'USD/HKD': 10, 'USD/SEK': 10, 'USD/NOK': 10,
    'USD/DKK': 10, 'USD/ZAR': 10, 'USD/MXN': 10, 'USD/TRY': 10,
    'USD/CNH': 10, 'USD/INR': 10,
    'XAU/USD': 10, 'XAG/USD': 50,
    'BTC/USD': 100, 'ETH/USD': 10, 'XRP/USD': 1,
}

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)     
    username = db.Column(db.String(20), unique=True, nullable=False)
    email = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    trades = db.relationship('Trade', backref='trader', lazy=True)

class Trade(db.Model):
    id = db.Column(db.Integer, primary_key=True)      
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    pair = db.Column(db.String(20), nullable=False)
    direction = db.Column(db.String(4), nullable=False)
    entry = db.Column(db.Float, nullable=False)
    exit = db.Column(db.Float, nullable=False)
    lot_size = db.Column(db.Float, default=1.0)
    profit_loss = db.Column(db.Float, default=0.0)
    profit_loss_ngn = db.Column(db.Float, default=0.0)
    profit_loss_pips = db.Column(db.Float, default=0.0)
    notes = db.Column(db.String(500))
    strategy = db.Column(db.String(50))
    emotion = db.Column(db.String(50))
    trade_date = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def calculate_pnl(self):
        """Calculate profit/loss"""
        if 'JPY' in self.pair and not self.pair.startswith('JPY/'):
            pip_size = 0.01
        else:
            pip_size = 0.0001
        
        if self.direction == 'BUY':
            price_diff = self.exit - self.entry
        else:
            price_diff = self.entry - self.exit
        
        self.profit_loss_pips = round(price_diff / pip_size, 2)
        pip_value_per_lot = PIP_VALUES.get(self.pair, 10)
        pip_value = pip_value_per_lot * self.lot_size
        self.profit_loss = round(self.profit_loss_pips * pip_value, 2)
        self.profit_loss_ngn = round(self.profit_loss * EXCHANGE_RATE, 2)

@app.context_processor
def utility_processor():
    def usd_to_ngn(usd_amount):
        if usd_amount is None:
            return 0
        return round(usd_amount * EXCHANGE_RATE, 2)
    
    def format_currency(amount, currency='USD'):
        if amount is None:
            amount = 0
        
        if currency == 'NGN':
            return f"₦{usd_to_ngn(amount):,.2f}"
        elif currency == 'USD':
            return f"${amount:,.2f}"
        else:
            return f"{amount:,.2f}"
    
    def get_all_pairs():
        return sorted(PIP_VALUES.keys())
    
    return dict(
        usd_to_ngn=usd_to_ngn,
        format_currency=format_currency,
        get_all_pairs=get_all_pairs,
        EXCHANGE_RATE=EXCHANGE_RATE,
    )

@app.route("/")
def home():
    if 'user_id' in session:
        return redirect('/dashboard')
    return render_template("home.html")

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect('/dashboard')
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        
        if not username or not email or not password:
            flash('All fields are required!', 'error')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters', 'error')
            return render_template('register.html')
        
        existing_user = User.query.filter(
            (User.username == username) | (User.email == email)
        ).first()
        
        if existing_user:
            flash('Username or email already exists!', 'error')
            return render_template('register.html')
        
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, email=email, password=hashed_password)
        
        try:
            db.session.add(new_user)
            db.session.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect('/login')
        except Exception as e:
            db.session.rollback()
            flash('An error occurred. Please try again.', 'error')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect('/dashboard')
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            flash('Please enter both username and password', 'error')
            return render_template('login.html')
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Login successful!', 'success')
            return redirect('/dashboard')
        else:
            flash('Invalid username or password', 'error')
    
    return render_template("login.html")

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        flash('Please login first!', 'error')
        return redirect('/login')
    
    user_trades = Trade.query.filter_by(user_id=session['user_id']).order_by(Trade.trade_date.desc()).all()
    
    total_trades = len(user_trades)
    winning_trades = [t for t in user_trades if t.profit_loss > 0]
    losing_trades = [t for t in user_trades if t.profit_loss < 0]
    breakeven_trades = [t for t in user_trades if t.profit_loss == 0]
    
    total_pnl_usd = sum(t.profit_loss for t in user_trades)
    total_pnl_ngn = sum(t.profit_loss_ngn for t in user_trades)
    total_pips = sum(t.profit_loss_pips for t in user_trades)
    
    win_rate = 0
    if total_trades > 0:
        win_rate = (len(winning_trades) / total_trades) * 100
    
    avg_win_usd = 0
    avg_win_ngn = 0
    if winning_trades:
        avg_win_usd = sum(t.profit_loss for t in winning_trades) / len(winning_trades)
        avg_win_ngn = sum(t.profit_loss_ngn for t in winning_trades) / len(winning_trades)
    
    avg_loss_usd = 0
    avg_loss_ngn = 0
    if losing_trades:
        avg_loss_usd = sum(t.profit_loss for t in losing_trades) / len(losing_trades)
        avg_loss_ngn = sum(t.profit_loss_ngn for t in losing_trades) / len(losing_trades)
    
    stats = {
        'total_trades': total_trades,
        'winning_trades': len(winning_trades),
        'losing_trades': len(losing_trades),
        'breakeven_trades': len(breakeven_trades),
        'win_rate': round(win_rate, 1),
        'total_pnl_usd': round(total_pnl_usd, 2),
        'total_pnl_ngn': round(total_pnl_ngn, 2),
        'total_pips': round(total_pips, 1),
        'avg_win_usd': round(avg_win_usd, 2),
        'avg_win_ngn': round(avg_win_ngn, 2),
        'avg_loss_usd': round(avg_loss_usd, 2),
        'avg_loss_ngn': round(avg_loss_ngn, 2),
        'exchange_rate': EXCHANGE_RATE,
    }
    
    recent_trades = user_trades[:10]
    
    return render_template('dashboard.html', 
                         trades=recent_trades,
                         stats=stats,
                         username=session.get('username'))

@app.route('/trade', methods=['GET', 'POST'])
def trade():
    if 'user_id' not in session:
        flash('Please login first!', 'error')
        return redirect('/login')
    
    if request.method == 'POST':
        pair = request.form.get('pair', '').upper().strip()
        direction = request.form.get('direction', 'BUY')
        entry = request.form.get('entry', '0')
        exit_price = request.form.get('exit', '0')
        lot_size = request.form.get('lot_size', '1.0')
        notes = request.form.get('notes', '').strip()
        strategy = request.form.get('strategy', '').strip()
        emotion = request.form.get('emotion', '').strip()
        
        if not pair or pair not in PIP_VALUES:
            flash('Please select a valid currency pair', 'error')
            return render_template('trade.html')
        
        try:
            entry = float(entry)
            exit_price = float(exit_price)
            lot_size = float(lot_size)
        except ValueError:
            flash('Please enter valid numbers', 'error')
            return render_template('trade.html')
        
        new_trade = Trade(
            user_id=session['user_id'],
            pair=pair,
            direction=direction,
            entry=entry,
            exit=exit_price,
            lot_size=lot_size,
            notes=notes,
            strategy=strategy,
            emotion=emotion
        )
        
        new_trade.calculate_pnl()
        
        try:
            db.session.add(new_trade)
            db.session.commit()
            flash('Trade added successfully!', 'success')
            return redirect('/dashboard')
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'error')
    
    return render_template('trade.html')

@app.route('/trades')
def all_trades():
    if 'user_id' not in session:
        flash('Please login first!', 'error')
        return redirect('/login')
    
    user_trades = Trade.query.filter_by(user_id=session['user_id']).order_by(Trade.trade_date.desc()).all()
    return render_template('trades.html', trades=user_trades)

@app.route('/edit_trade/<int:trade_id>', methods=['GET', 'POST'])
def edit_trade(trade_id):
    if 'user_id' not in session:
        return redirect('/login')
    
    trade = Trade.query.filter_by(id=trade_id, user_id=session['user_id']).first()
    if not trade:
        flash('Trade not found', 'error')
        return redirect('/dashboard')
    
    if request.method == 'POST':
        trade.pair = request.form.get('pair', '').upper().strip()
        trade.direction = request.form.get('direction', 'BUY')
        trade.entry = float(request.form.get('entry', 0))
        trade.exit = float(request.form.get('exit', 0))
        trade.lot_size = float(request.form.get('lot_size', 1.0))
        trade.notes = request.form.get('notes', '')
        trade.strategy = request.form.get('strategy', '')
        trade.emotion = request.form.get('emotion', '')
        
        trade.calculate_pnl()
        
        try:
            db.session.commit()
            flash('Trade updated!', 'success')
            return redirect('/dashboard')
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'error')
    
    return render_template('edit_trade.html', trade=trade)

@app.route('/delete_trade/<int:trade_id>', methods=['POST'])
def delete_trade(trade_id):
    if 'user_id' not in session:
        return redirect('/login')
    
    trade = Trade.query.filter_by(id=trade_id, user_id=session['user_id']).first()
    if trade:
        db.session.delete(trade)
        db.session.commit()
        flash('Trade deleted', 'success')
    
    return redirect('/dashboard')

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user_id' not in session:
        return redirect('/login')
    
    global EXCHANGE_RATE
    
    if request.method == 'POST':
        try:
            new_rate = float(request.form.get('exchange_rate', EXCHANGE_RATE))
            if new_rate > 0:
                EXCHANGE_RATE = new_rate
                flash(f'Exchange rate updated to ₦{EXCHANGE_RATE:,.2f}/$', 'success')
                
                trades = Trade.query.filter_by(user_id=session['user_id']).all()
                for trade in trades:
                    trade.profit_loss_ngn = round(trade.profit_loss * EXCHANGE_RATE, 2)
                db.session.commit()
        except ValueError:
            flash('Enter valid rate', 'error')
    
    return render_template('settings.html', exchange_rate=EXCHANGE_RATE)

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out', 'info')
    return redirect('/')

def init_database():
    with app.app_context():
        try:
            db.create_all()
            print(f"✓ Database ready: {DB_PATH}")
            
            # Check for missing columns
            conn = sqlite3.connect(str(DB_PATH))
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(trade)")
            columns = [col[1] for col in cursor.fetchall()]
            
            missing = []
            for col in ['profit_loss_ngn', 'profit_loss_pips', 'strategy', 'emotion']:
                if col not in columns:
                    missing.append(col)
            
            if missing:
                print(f"Adding missing columns: {missing}")
                for col in missing:
                    if col in ['profit_loss_ngn', 'profit_loss_pips']:
                        cursor.execute(f"ALTER TABLE trade ADD COLUMN {col} FLOAT DEFAULT 0.0")
                    else:
                        cursor.execute(f"ALTER TABLE trade ADD COLUMN {col} TEXT")
            
            conn.commit()
            conn.close()
            
            print(f"✓ Exchange rate: ₦{EXCHANGE_RATE:,}/$")
            print(f"✓ Pairs: {len(PIP_VALUES)}")
            
        except Exception as e:
            print(f"✗ Error: {e}")

if __name__ == "__main__":
    print("=" * 60)
    print("🚀 FX TRADING JOURNAL")
    print("=" * 60)
    
    init_database()
    
    print("\n✅ Server: http://localhost:5000")
    print("⏹️  Ctrl+C to stop\n")
    
    app.run(debug=True, port=5000)