# app.py (新增投票功能後的完整程式碼)

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin, LoginManager, login_user, logout_user, current_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

# --- 設定 Flask 應用程式 ---
app = Flask(__name__)
# SECRET_KEY 用於保護 Session 和 Flash 訊息。請替換成一串複雜的字串！
app.config['SECRET_KEY'] = 'your_very_secret_key_please_change_this_in_production' 
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///data.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- 設定 Flask-Login ---
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # 未登入者嘗試存取保護頁面時導向的視圖

@login_manager.user_loader
def load_user(user_id):
    # 這是 Flask-Login 用來根據 ID 重新載入使用者的回呼函數
    return User.query.get(int(user_id))

# --- 定義資料庫模型 ---

# 1. 使用者模型 (新增管理者/學生)
class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    is_admin = db.Column(db.Boolean, default=False) # 是否為管理員

    def set_password(self, password):
        # 使用雜湊加密密碼
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        # 檢查密碼是否匹配
        return check_password_hash(self.password_hash, password)

# 2. 網站設定模型 (用於儲存可變動的網站內容，如畢業口號)
class SiteSetting(db.Model):
    __tablename__ = 'site_settings'
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.Text, nullable=False)

# 3. 留言板模型 (沿用)
class Message(db.Model):
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# 4. 投票主題模型 (沿用)
class Poll(db.Model):
    __tablename__ = 'polls'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, default=True) 
    options = db.relationship('PollOption', backref='poll', lazy='dynamic') 

# 5. 投票選項模型 (沿用)
class PollOption(db.Model):
    __tablename__ = 'poll_options'
    id = db.Column(db.Integer, primary_key=True)
    poll_id = db.Column(db.Integer, db.ForeignKey('polls.id'), nullable=False)
    text = db.Column(db.String(100), nullable=False)
    votes = db.Column(db.Integer, default=0) 

# --- 資料庫初始化 ---
def get_setting(key):
    # 輔助函數：取得網站設定值
    setting = SiteSetting.query.get(key)
    return setting.value if setting else ''

def set_setting(key, value):
    # 輔助函數：設定網站設定值
    setting = SiteSetting.query.get(key)
    if setting:
        setting.value = value
    else:
        setting = SiteSetting(key=key, value=value)
        db.session.add(setting)
    db.session.commit()


# --- 資料庫初始化 ---

@app.before_first_request
def create_and_initialize_tables():
    db.create_all()
    
    # 初始化網站設定
    if SiteSetting.query.count() == 0:
        set_setting('grad_slogan', '啟程：夢想在遠方閃耀')
        set_setting('grad_date', '2026-06-15T10:00:00')
        db.session.commit()
    
    # 初始化預設管理員 (如果沒有使用者)
    if User.query.count() == 0:
        admin_user = User(username='admin', is_admin=True)
        admin_user.set_password('admin123') # 請在實際部署中更換密碼！
        db.session.add(admin_user)
        db.session.commit()
        print("已建立預設管理員帳號: admin / admin123")
    
    # 初始化預設投票 (沿用)
    if Poll.query.count() == 0:
        default_poll = Poll(title='畢業典禮背景音樂票選', is_active=True)
        db.session.add(default_poll)
        db.session.commit() 
        options_data = ['五月天 - 乾杯', '蘇打綠 - 當我們一起走過', '畢業歌 A', '畢業歌 B']
        for text in options_data:
            option = PollOption(poll_id=default_poll.id, text=text)
            db.session.add(option)
        db.session.commit()

# --- 網站路由設定 ---

# 首頁路由
@app.route('/')
def index():
    messages = Message.query.order_by(Message.timestamp.desc()).all()
    active_poll = Poll.query.filter_by(is_active=True).first()
    
    # 取得網站設定
    slogan = get_setting('grad_slogan')
    grad_date = get_setting('grad_date')
    
    return render_template('index.html', messages=messages, active_poll=active_poll, 
                           slogan=slogan, grad_date=grad_date)

# 註冊路由
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index')) # 已登入則導向首頁

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user:
            flash('使用者名稱已被註冊。', 'error')
            return redirect(url_for('register'))

        new_user = User(username=username, is_admin=False) # 註冊使用者預設非管理員
        new_user.set_password(password)
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('註冊成功！請登入。', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

# 登入路由
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash('登入成功。', 'success')
            # 導向使用者登入前嘗試存取的頁面，預設為首頁
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        else:
            flash('無效的使用者名稱或密碼。', 'error')

    return render_template('login.html')

# 登出路由
@app.route('/logout')
@login_required # 只有登入者才能登出
def logout():
    logout_user()
    flash('您已登出。', 'success')
    return redirect(url_for('index'))

# 管理員頁面路由 (受保護)
@app.route('/admin', methods=['GET', 'POST'])
@login_required # 必須登入
def admin_panel():
    # 額外檢查是否為管理員
    if not current_user.is_admin:
        flash('權限不足，請以管理員身份登入。', 'error')
        return redirect(url_for('index'))

    if request.method == 'POST':
        # 處理網站內容修改
        new_slogan = request.form.get('slogan')
        new_date = request.form.get('grad_date')

        if new_slogan:
            set_setting('grad_slogan', new_slogan)
        if new_date:
            set_setting('grad_date', new_date)

        flash('網站設定已更新！', 'success')
        return redirect(url_for('admin_panel'))

    # 取得當前設定值
    current_slogan = get_setting('grad_slogan')
    current_date = get_setting('grad_date')
    
    # 取得所有註冊使用者列表
    users = User.query.all()

    return render_template('admin_panel.html', 
                           current_slogan=current_slogan, 
                           current_date=current_date,
                           users=users)

# 處理留言表單 (保持不變)
@app.route('/submit_message', methods=['POST'])
def submit_message():
    # ... (程式碼與前次相同) ...
    if request.method == 'POST':
        user_name = request.form['name']
        user_content = request.form['content']
        new_message = Message(name=user_name, content=user_content)
        
        try:
            db.session.add(new_message)
            db.session.commit()
            flash('留言成功！感謝您的祝福。', 'success') # 使用 flash 訊息
            return redirect(url_for('index') + '#message') # 重導向並定位到留言板
        except:
            db.session.rollback()
            flash('儲存留言時發生錯誤。', 'error')
            return redirect(url_for('index') + '#message')


# 1. 投票頁面顯示路由
@app.route('/vote')
def vote():
    # 取得目前開放的投票 (假設只有一個)
    poll = Poll.query.filter_by(is_active=True).first_or_404()
    # 取得該投票的所有選項
    options = PollOption.query.filter_by(poll_id=poll.id).all()
    
    # render_template 會自動去 templates/vote.html 找檔案
    return render_template('vote.html', poll=poll, options=options)

# 2. 處理投票提交路由
@app.route('/submit_vote', methods=['POST'])
def submit_vote():
    # 獲取使用者選擇的選項 ID
    selected_option_id = request.form.get('option_id')
    
    if not selected_option_id:
        flash('請選擇一個選項！', 'warning')
        return redirect(url_for('vote'))
        
    try:
        # 查詢選項
        option = PollOption.query.get_or_404(selected_option_id)
        
        # 增加票數
        option.votes += 1
        db.session.commit()
        
        flash('投票成功！感謝您的參與。', 'success')
        return redirect(url_for('vote_results')) # 導向結果頁
    except:
        db.session.rollback()
        flash('投票過程中發生錯誤。', 'error')
        return redirect(url_for('vote'))

# 3. 投票結果頁面
@app.route('/vote_results')
def vote_results():
    poll = Poll.query.filter_by(is_active=True).first_or_404()
    # 取得選項並按票數降序排列
    options = PollOption.query.filter_by(poll_id=poll.id).order_by(PollOption.votes.desc()).all()
    
    # 計算總票數
    total_votes = sum(option.votes for option in options)
    
    return render_template('vote_results.html', poll=poll, options=options, total_votes=total_votes)


# --- 啟動應用程式 ---
if __name__ == '__main__':
    with app.app_context():
        # 確保資料庫和預設資料已初始化
        create_and_initialize_tables() 
    app.run(debug=True)
