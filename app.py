"""
QRCapture Waitlist - Simple, elegant waitlist for QRCapture launch
"""
import os
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'waitlist-secret-key-change-in-prod')

# Database
DATABASE_URL = os.environ.get('DATABASE_URL', 'sqlite:///waitlist.db')
if DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# =============================================================================
# MODELS
# =============================================================================

class WaitlistEntry(db.Model):
    __tablename__ = 'waitlist_entries'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    name = db.Column(db.String(255))
    business_name = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    source = db.Column(db.String(50), default='website')  # website, referral, social
    referral_code = db.Column(db.String(50))
    
    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'name': self.name,
            'business_name': self.business_name,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'source': self.source
        }

# =============================================================================
# ROUTES
# =============================================================================

@app.route('/')
def home():
    """Landing page with waitlist signup"""
    count = WaitlistEntry.query.count()
    return render_template('landing.html', waitlist_count=count)

@app.route('/join', methods=['POST'])
def join_waitlist():
    """Handle waitlist signup"""
    try:
        email = request.form.get('email', '').strip().lower()
        name = request.form.get('name', '').strip()
        business_name = request.form.get('business_name', '').strip()
        source = request.form.get('source', 'website')
        
        if not email:
            return render_template('landing.html', error='Please enter your email', waitlist_count=WaitlistEntry.query.count())
        
        # Check if already exists
        existing = WaitlistEntry.query.filter_by(email=email).first()
        if existing:
            return render_template('success.html', already_joined=True, position=existing.id)
        
        # Create entry
        entry = WaitlistEntry(
            email=email,
            name=name,
            business_name=business_name,
            source=source
        )
        db.session.add(entry)
        db.session.commit()
        
        position = entry.id
        return render_template('success.html', position=position, email=email)
        
    except Exception as e:
        app.logger.error(f"Waitlist signup error: {e}")
        db.session.rollback()
        return render_template('landing.html', error='Something went wrong. Please try again.', waitlist_count=WaitlistEntry.query.count())

@app.route('/api/join', methods=['POST'])
def api_join():
    """API endpoint for waitlist signup"""
    try:
        data = request.get_json() or {}
        email = data.get('email', '').strip().lower()
        name = data.get('name', '').strip()
        business_name = data.get('business_name', '').strip()
        
        if not email:
            return jsonify({'error': 'Email required'}), 400
        
        existing = WaitlistEntry.query.filter_by(email=email).first()
        if existing:
            return jsonify({'status': 'already_joined', 'position': existing.id})
        
        entry = WaitlistEntry(email=email, name=name, business_name=business_name)
        db.session.add(entry)
        db.session.commit()
        
        return jsonify({'status': 'joined', 'position': entry.id})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/admin')
def admin():
    """Simple admin view - protect with env var in production"""
    admin_key = request.args.get('key')
    if admin_key != os.environ.get('ADMIN_KEY', 'qrcapture-admin-2026'):
        return 'Unauthorized', 401
    
    entries = WaitlistEntry.query.order_by(WaitlistEntry.created_at.desc()).all()
    total = len(entries)
    return render_template('admin.html', entries=entries, total=total)

@app.route('/admin/export')
def export_csv():
    """Export waitlist as CSV"""
    admin_key = request.args.get('key')
    if admin_key != os.environ.get('ADMIN_KEY', 'qrcapture-admin-2026'):
        return 'Unauthorized', 401
    
    import csv
    from io import StringIO
    from flask import Response
    
    entries = WaitlistEntry.query.order_by(WaitlistEntry.created_at.desc()).all()
    
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Email', 'Name', 'Business', 'Signed Up', 'Source'])
    
    for entry in entries:
        writer.writerow([
            entry.email,
            entry.name or '',
            entry.business_name or '',
            entry.created_at.strftime('%Y-%m-%d %H:%M') if entry.created_at else '',
            entry.source or ''
        ])
    
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=qrcapture-waitlist.csv'}
    )

@app.route('/health')
def health():
    return jsonify({'status': 'ok'})

# =============================================================================
# INIT
# =============================================================================

@app.before_request
def ensure_db():
    if not hasattr(app, '_db_initialized'):
        db.create_all()
        app._db_initialized = True

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5001)
