from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, get_flashed_messages
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
import os
import json
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from jinja2 import Environment

# 自定义Flash消息装饰器
def flash_to_json(view_func):
    def wrapped_view(*args, **kwargs):
        response = view_func(*args, **kwargs)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            messages = []
            for category, message in get_flashed_messages(with_categories=True):
                messages.append({'type': category, 'message': message})
            if messages:
                if isinstance(response, str):
                    return jsonify({'status': 'success', 'messages': messages, 'data': response})
                elif hasattr(response, 'json'):
                    data = response.json
                    data['messages'] = messages
                    return response
                else:
                    return jsonify({'status': 'success', 'messages': messages})
        return response
    
    # 保持原始函数的名称和文档字符串
    wrapped_view.__name__ = view_func.__name__
    wrapped_view.__doc__ = view_func.__doc__
    return wrapped_view

# 已在顶部导入这些模块

# ------------------------------
# Flask 应用初始化
# ------------------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-key'  # 用于 flash 消息，可按需修改

# 配置多个模板文件夹路径
templates_dir = os.path.join(os.path.dirname(__file__), 'templates')
app_templates_dir = os.path.join(os.path.dirname(__file__), 'app', 'templates')
print(f"模板目录1: {templates_dir}")
print(f"模板目录2: {app_templates_dir}")
from jinja2 import ChoiceLoader, FileSystemLoader
app.jinja_loader = ChoiceLoader([
    FileSystemLoader(templates_dir),
    FileSystemLoader(app_templates_dir)
])
# ------------------------------
# 数据库配置：支持本地SQLite和Vercel PostgreSQL
# ------------------------------
import os

# 检查是否在Vercel环境中
if os.environ.get('VERCEL'):
    # Vercel环境使用PostgreSQL
    database_url = os.environ.get('DATABASE_URL')
    if database_url:
        app.config['SQLALCHEMY_DATABASE_URI'] = database_url
        print("使用Vercel PostgreSQL数据库")
    else:
        # 如果没有DATABASE_URL，使用内存数据库作为fallback
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        print("警告：未找到DATABASE_URL，使用内存数据库")
else:
    # 本地开发环境使用SQLite
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DB_FILE = os.path.join(BASE_DIR, 'instance', 'campus_board.db')

    # 确保 instance 文件夹存在
    instance_dir = os.path.join(BASE_DIR, 'instance')
    if not os.path.exists(instance_dir):
        os.makedirs(instance_dir, exist_ok=True)
        print(f"Created instance directory: {instance_dir}")

    print(f"BASE_DIR: {BASE_DIR}")
    print(f"DB_FILE: {DB_FILE}")
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_FILE}'
    print(f"SQLALCHEMY_DATABASE_URI: {app.config['SQLALCHEMY_DATABASE_URI']}")

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# 文件上传配置
if os.environ.get('VERCEL'):
    # Vercel环境中的上传目录
    app.config['UPLOAD_FOLDER'] = '/tmp/uploads'
else:
    # 本地开发环境
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static', 'uploads')

app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024  # 2MB limit
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# 初始化LoginManager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = '请先登录才能访问此页面'
login_manager.login_message_category = 'warning'
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# 初始化数据库
from database_manager import init_db_manager

db = SQLAlchemy()
db.init_app(app)

# Custom Jinja2 filter for relative time
def time_ago(dt):
    now = datetime.now()
    diff = now - dt
    
    if diff < timedelta(minutes=1):
        return '刚刚'
    elif diff < timedelta(hours=1):
        return f'{int(diff.seconds / 60)}分钟前'
    elif diff < timedelta(days=1):
        return f'{int(diff.seconds / 3600)}小时前'
    elif diff < timedelta(days=30):
        return f'{diff.days}天前'
    elif diff < timedelta(days=365):
        return f'{int(diff.days / 30)}个月前'
    else:
        return f'{int(diff.days / 365)}年前'

app.jinja_env.filters['time_ago'] = time_ago

# 初始化数据库管理器，提供自动备份和完整性检查功能
db_manager = init_db_manager(app)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    plain_password = db.Column(db.String(128), nullable=True)  # 存储明文密码
    email = db.Column(db.String(120), unique=True, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    posts = db.relationship('Post', backref='author', lazy=True)
    
    @property
    def is_admin(self):
        """判断是否为管理员"""
        return self.username == 'admin'
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        self.plain_password = password  # 同时存储明文密码
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Post(db.Model):
    __tablename__ = 'posts'

    id = db.Column(db.Integer, primary_key=True)  # 主键
    title = db.Column(db.String(120), nullable=False)  # 标题，非空
    content = db.Column(db.Text, nullable=False)  # 内容，非空
    contact = db.Column(db.String(120), nullable=False)  # 联系方式，非空
    category = db.Column(db.String(80))  # 分类，可空
    status = db.Column(db.String(20), default='approved')  # 状态，默认为已通过
    create_time = db.Column(db.DateTime, default=datetime.now)  # 创建时间，默认本地时间
    image_filename = db.Column(db.String(100), nullable=True)
    extra_data = db.Column(db.Text, nullable=True)
    reject_reason = db.Column(db.Text, nullable=True)  # 拒绝原因，可空
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)  # 用户外键，关联到users表的id字段
    likes = db.Column(db.Integer, default=0)  # 点赞数，默认0

    def __repr__(self):
        return f'<Post {self.title}>'

# 评论模型
class Comment(db.Model):
    __tablename__ = 'comments'
    
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)  # 评论内容
    post_id = db.Column(db.Integer, db.ForeignKey('posts.id', ondelete='CASCADE'), nullable=False)  # 关联帖子ID
    create_time = db.Column(db.DateTime, default=datetime.now)  # 创建时间
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)  # 评论者ID
    
    post = db.relationship('Post', backref=db.backref('comments', cascade='all, delete-orphan'), lazy=True)
    user = db.relationship('User', backref=db.backref('comments', cascade='all, delete-orphan'), lazy=True)
    
    def __repr__(self):
        return f'<Comment {self.id}>'

# 私信模型
class Message(db.Model):
    __tablename__ = 'messages'
    
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)  # 消息内容
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)  # 发送者ID
    receiver_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)  # 接收者ID
    create_time = db.Column(db.DateTime, default=datetime.now)  # 创建时间
    is_read = db.Column(db.Boolean, default=False)  # 是否已读
    
    sender = db.relationship('User', foreign_keys=[sender_id], backref=db.backref('sent_messages', cascade='all, delete-orphan'), lazy=True)
    receiver = db.relationship('User', foreign_keys=[receiver_id], backref=db.backref('received_messages', cascade='all, delete-orphan'), lazy=True)
    
    def __repr__(self):
        return f'<Message {self.id}>'

# 通知模型
def get_or_create_notification_table():
    # 检查通知表是否存在
    from sqlalchemy import inspect
    inspector = inspect(db.engine)
    
    # 检查单数形式的表名'notification'
    has_table = inspector.has_table('notification')
    print(f"检查通知表: {'存在' if has_table else '不存在'}")
    
    # 如果表不存在，可以选择创建，但现在我们已经知道表存在，所以不需要创建逻辑

class Notification(db.Model):
    __tablename__ = 'notification'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    related_post_id = db.Column(db.Integer, nullable=True)  # 关联的帖子ID
    
    user = db.relationship('User', backref=db.backref('notifications', cascade='all, delete-orphan'))
    
    def __repr__(self):
        return f'<Notification {self.title}>'

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'is_read': self.is_read,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'related_post_id': self.related_post_id
        }

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def allowed_file(filename):
    """判断文件扩展名是否允许"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/@vite/client')
def vite_client():
    return '', 204

# ------------------------------
# 数据模型已在上方定义
# ------------------------------

# ------------------------------
# 简单测试路由
# ------------------------------
@app.route('/')
def index():
    query = Post.query.filter_by(status='approved')

    # 关键字搜索
    search_query = request.args.get('search')
    if search_query:
        query = query.filter(db.or_(Post.title.like(f'%{search_query}%'), Post.content.like(f'%{search_query}%')))

    # 仅看有图
    has_image = request.args.get('has_image')
    if has_image == '1':
        query = query.filter(Post.image_filename.isnot(None))

    # 排序
    sort_by = request.args.get('sort', '-create_time')
    if sort_by == '-create_time':
        query = query.order_by(Post.create_time.desc())
    elif sort_by == 'create_time':
        query = query.order_by(Post.create_time.asc())
    elif sort_by == 'title':
        query = query.order_by(Post.title.asc())
    elif sort_by == '-title':
        query = query.order_by(Post.title.desc())

    # 分页
    page = request.args.get('page', 1, type=int)
    per_page = 10
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    posts = pagination.items
    
    return render_template('index.html', posts=posts, pagination=pagination)

@app.route('/category/<string:cat_name>')
def category_page(cat_name):
    query = Post.query.filter_by(status='approved')

    if cat_name == '其他':
        predefined_categories = ['闲置转让', '学习拼团', '活动召集']
        query = query.filter(Post.category.notin_(predefined_categories))
    else:
        query = query.filter_by(category=cat_name)

    # 关键字搜索
    search_query = request.args.get('search')
    if search_query:
        query = query.filter(db.or_(Post.title.like(f'%{search_query}%'), Post.content.like(f'%{search_query}%')))

    # 仅看有图
    has_image = request.args.get('has_image')
    if has_image == '1':
        query = query.filter(Post.image_filename.isnot(None))

    # 排序
    sort_by = request.args.get('sort', '-create_time')
    if sort_by == '-create_time':
        query = query.order_by(Post.create_time.desc())
    elif sort_by == 'create_time':
        query = query.order_by(Post.create_time.asc())
    elif sort_by == 'title':
        query = query.order_by(Post.title.asc())
    elif sort_by == '-title':
        query = query.order_by(Post.title.desc())

    # 分页
    page = request.args.get('page', 1, type=int)
    per_page = 10
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    posts = pagination.items
    
    return render_template('category.html', posts=posts, page_title=cat_name, pagination=pagination)

@app.route('/test_post_form')
def test_post_form():
    return render_template('test_post.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # 验证表单数据
        if not username or not password or not confirm_password:
            flash('请填写所有必填字段', 'error')
            return redirect(url_for('register'))
        
        if password != confirm_password:
            flash('两次输入的密码不一致', 'error')
            return redirect(url_for('register'))
        
        # 检查用户名是否已存在
        if User.query.filter_by(username=username).first():
            flash('用户名已被注册', 'error')
            return redirect(url_for('register'))
        
        # 创建新用户
        new_user = User(username=username)
        new_user.set_password(password)
        # 存储明文密码
        new_user.plain_password = password
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('注册成功，请登录', 'success')
        return redirect(url_for('login'))
    
    # 注册模板位于app/templates/auth/目录下
    return render_template('auth/register.html')

@app.route('/login', methods=['GET', 'POST'])
@flash_to_json
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash('登录成功', 'success')
            return redirect(url_for('index'))
        else:
            flash('用户名或密码错误', 'error')
            return redirect(url_for('login'))
    
    # 登录模板位于app/templates/auth/目录下
    return render_template('auth/login.html')

@app.route('/logout')
@login_required
@flash_to_json
def logout():
    logout_user()
    flash('已成功注销', 'success')
    return redirect(url_for('index'))


@app.route('/post/<int:post_id>')

@app.route('/create_post', methods=['GET', 'POST'])
@login_required
@flash_to_json
def create_post():
    print("create_post route accessed")
    print(f"Request method: {request.method}")
    
    if request.method == 'POST':
        # Log all form data for debugging
        print(f"Form data received: {request.form}")
        print(f"Files received: {list(request.files.keys())}")
        
        # 表单验证
        if not request.form.get('title'):
            flash('标题不能为空', 'error')
            return redirect(url_for('create_post'))
        
        if not request.form.get('content'):
            flash('内容不能为空', 'error')
            return redirect(url_for('create_post'))
            
        if not request.form.get('contact'):
            flash('联系方式不能为空', 'error')
            return redirect(url_for('create_post'))
            
        if not request.form.get('category'):
            flash('请选择分类', 'error')
            return redirect(url_for('create_post'))
        
        try:
            title = request.form['title']
            content = request.form['content']
            contact = request.form['contact']
            category = request.form['category']
            
            # 文件上传错误处理
            image_filename = None
            if 'image' in request.files:
                image = request.files['image']
                if image and image.filename:
                    # 检查文件扩展名
                    if not allowed_file(image.filename):
                        flash(f'不支持的文件格式，请上传 {", ".join(ALLOWED_EXTENSIONS)} 格式的图片', 'error')
                        return redirect(url_for('create_post'))
                    
                    # 检查文件大小
                    if len(image.read()) > app.config['MAX_CONTENT_LENGTH']:
                        flash(f'文件大小超过限制（最大 {app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)}MB）', 'error')
                        return redirect(url_for('create_post'))
                    
                    # 重置文件指针
                    image.seek(0)
                    
                    try:
                        filename = secure_filename(image.filename)
                        image_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
                        image.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
                        print(f"Image uploaded: {image_filename}")
                    except Exception as e:
                        print(f"Error saving image: {str(e)}")
                        flash('图片保存失败，请重试', 'error')
                        return redirect(url_for('create_post'))

            # 处理额外数据
            extra_data = {}
            if category == '闲置转让':
                extra_data['price'] = request.form.get('price')
                extra_data['location'] = request.form.get('location')
                extra_data['pickup_method'] = request.form.get('pickup_method')
            elif category == '学习拼团':
                extra_data['gender_requirement'] = request.form.get('gender_requirement')
            elif category == '活动召集':
                extra_data['activity_location'] = request.form.get('activity_location')
                extra_data['activity_time'] = request.form.get('activity_time')

            # 创建帖子时关联当前登录的用户
            new_post = Post(title=title, content=content, contact=contact, category=category, 
                           image_filename=image_filename, extra_data=json.dumps(extra_data) if extra_data else None,
                           user_id=current_user.id)
            
            try:
                db.session.add(new_post)
                db.session.commit()
                print("Post created successfully!")
                flash('信息已提交，等待审核！', 'success')
                return redirect(url_for('index'))
            except Exception as e:
                db.session.rollback()
                print(f"Database error: {str(e)}")
                flash('数据保存失败，请重试', 'error')
                return redirect(url_for('create_post'))
                
        except KeyError as e:
            print(f"Missing form field: {str(e)}")
            flash(f'表单缺少必要字段: {str(e)}', 'error')
            return redirect(url_for('create_post'))
        except Exception as e:
            print(f"Error creating post: {str(e)}")
            import traceback
            traceback.print_exc()
            flash('发布失败，请重试！', 'error')
            return redirect(url_for('create_post'))
    return render_template('post/create_post.html')

def post_to_dict(post):
    return {
        'id': post.id,
        'title': post.title,
        'content': post.content,
        'contact': post.contact,
        'category': post.category,
        'status': post.status,
        'create_time': post.create_time.isoformat()
    }

# ------------------------------
# JSON API
# ------------------------------
@app.route('/api/posts', methods=['GET', 'POST'])
def api_posts():
    try:
        if request.method == 'POST':
            # 检查Content-Type
            if not request.is_json:
                return jsonify({'error': '请求必须是JSON格式', 'code': 'INVALID_CONTENT_TYPE'}), 415
            
            data = request.get_json() or {}
            
            # 必填字段验证
            required_fields = ['title', 'content', 'contact']
            missing_fields = [f for f in required_fields if f not in data or not data[f]]
            if missing_fields:
                return jsonify({
                    'error': '缺少必填字段', 
                    'code': 'MISSING_REQUIRED_FIELDS',
                    'fields': missing_fields
                }), 400
            
            # 字段长度验证
            if len(data['title']) > 100:
                return jsonify({'error': '标题长度不能超过100个字符', 'code': 'TITLE_TOO_LONG'}), 400
            if len(data['content']) > 5000:
                return jsonify({'error': '内容长度不能超过5000个字符', 'code': 'CONTENT_TOO_LONG'}), 400
            if len(data['contact']) > 100:
                return jsonify({'error': '联系方式长度不能超过100个字符', 'code': 'CONTACT_TOO_LONG'}), 400
            
            # 分类验证
            if 'category' in data and data['category']:
                valid_categories = ['闲置转让', '学习拼团', '活动召集', '其他']
                if data['category'] not in valid_categories:
                    return jsonify({
                        'error': '无效的分类', 
                        'code': 'INVALID_CATEGORY',
                        'valid_categories': valid_categories
                    }), 400
            
            try:
                new_post = Post(
                    title=data['title'],
                    content=data['content'],
                    contact=data['contact'],
                    category=data.get('category', ''),
                    user_id=current_user.id if current_user.is_authenticated else None
                )
                db.session.add(new_post)
                db.session.commit()
                response_data = post_to_dict(new_post)
                response_data['message'] = '帖子已提交，等待审核'
                return jsonify(response_data), 201
            except Exception as e:
                db.session.rollback()
                print(f"Database error: {str(e)}")
                return jsonify({'error': '数据库错误，请稍后重试', 'code': 'DATABASE_ERROR'}), 500
        else:
            # GET请求处理
            try:
                # 支持分页
                page = request.args.get('page', 1, type=int)
                per_page = request.args.get('per_page', 20, type=int)
                
                # 限制每页最大条数
                if per_page > 100:
                    per_page = 100
                
                # 支持按分类筛选
                category = request.args.get('category')
                query = Post.query
                
                if category:
                    query = query.filter_by(category=category)
                
                # 支持按状态筛选
                status = request.args.get('status')
                if status:
                    query = query.filter_by(status=status)
                
                # 默认按创建时间倒序
                query = query.order_by(Post.create_time.desc())
                
                # 分页
                pagination = query.paginate(page=page, per_page=per_page, error_out=False)
                posts = pagination.items
                
                return jsonify({
                    'posts': [post_to_dict(p) for p in posts],
                    'pagination': {
                        'total': pagination.total,
                        'pages': pagination.pages,
                        'page': page,
                        'per_page': per_page,
                        'has_next': pagination.has_next,
                        'has_prev': pagination.has_prev
                    }
                })
            except Exception as e:
                print(f"Error fetching posts: {str(e)}")
                return jsonify({'error': '获取帖子列表失败', 'code': 'FETCH_ERROR'}), 500
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return jsonify({'error': '服务器内部错误', 'code': 'INTERNAL_SERVER_ERROR'}), 500

@app.route('/api/posts/<int:post_id>', methods=['GET', 'PUT', 'DELETE'])
def api_post_detail(post_id):
    try:
        # 尝试获取帖子，如果不存在返回404
        try:
            post = Post.query.get_or_404(post_id)
        except Exception:
            return jsonify({'error': f'ID为{post_id}的帖子不存在', 'code': 'POST_NOT_FOUND'}), 404
        
        if request.method == 'GET':
            return jsonify(post_to_dict(post))
        
        elif request.method == 'PUT':
            # 检查Content-Type
            if not request.is_json:
                return jsonify({'error': '请求必须是JSON格式', 'code': 'INVALID_CONTENT_TYPE'}), 415
            
            data = request.get_json() or {}
            
            # 字段验证
            if 'title' in data and not data['title']:
                return jsonify({'error': '标题不能为空', 'code': 'EMPTY_TITLE'}), 400
            if 'content' in data and not data['content']:
                return jsonify({'error': '内容不能为空', 'code': 'EMPTY_CONTENT'}), 400
            if 'contact' in data and not data['contact']:
                return jsonify({'error': '联系方式不能为空', 'code': 'EMPTY_CONTACT'}), 400
            
            # 字段长度验证
            if 'title' in data and len(data['title']) > 100:
                return jsonify({'error': '标题长度不能超过100个字符', 'code': 'TITLE_TOO_LONG'}), 400
            if 'content' in data and len(data['content']) > 5000:
                return jsonify({'error': '内容长度不能超过5000个字符', 'code': 'CONTENT_TOO_LONG'}), 400
            if 'contact' in data and len(data['contact']) > 100:
                return jsonify({'error': '联系方式长度不能超过100个字符', 'code': 'CONTACT_TOO_LONG'}), 400
            
            # 分类验证
            if 'category' in data and data['category']:
                valid_categories = ['闲置转让', '学习拼团', '活动召集', '其他']
                if data['category'] not in valid_categories:
                    return jsonify({
                        'error': '无效的分类', 
                        'code': 'INVALID_CATEGORY',
                        'valid_categories': valid_categories
                    }), 400
            
            # 状态验证
            if 'status' in data:
                valid_statuses = ['pending', 'approved', 'rejected']
                if data['status'] not in valid_statuses:
                    return jsonify({
                        'error': '无效的状态', 
                        'code': 'INVALID_STATUS',
                        'valid_statuses': valid_statuses
                    }), 400
            
            try:
                # 更新字段
                for field in ['title', 'content', 'contact', 'category', 'status']:
                    if field in data:
                        setattr(post, field, data[field])
                
                # 更新后将状态设置为待审核（除非明确设置了状态）
                if 'status' not in data:
                    post.status = 'pending'
                
                db.session.commit()
                return jsonify(post_to_dict(post))
            except Exception as e:
                db.session.rollback()
                print(f"Database error: {str(e)}")
                return jsonify({'error': '更新帖子失败', 'code': 'UPDATE_ERROR'}), 500
        
        elif request.method == 'DELETE':
            try:
                db.session.delete(post)
                db.session.commit()
                return jsonify({'message': '删除成功'})
            except Exception as e:
                db.session.rollback()
                print(f"Error deleting post: {str(e)}")
                return jsonify({'error': '删除帖子失败', 'code': 'DELETE_ERROR'}), 500
    
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return jsonify({'error': '服务器内部错误', 'code': 'INTERNAL_SERVER_ERROR'}), 500


def get_openapi_spec():
    return {
        "openapi": "3.0.0",
        "info": {
            "title": "校园信息发布 API",
            "version": "1.0.0"
        },
        "paths": {
            "/api/posts": {
                "get": {
                    "summary": "获取全部帖子",
                    "responses": {"200": {"description": "成功"}}
                },
                "post": {
                    "summary": "创建帖子",
                    "requestBody": {"required": True},
                    "responses": {"201": {"description": "已创建"}}
                }
            },
            "/api/posts/{post_id}": {
                "get": {"summary": "获取单个帖子", "responses": {"200": {"description": "成功"}}},
                "put": {"summary": "更新帖子", "responses": {"200": {"description": "成功"}}},
                "delete": {"summary": "删除帖子", "responses": {"200": {"description": "成功"}}}
            }
        }
    }

@app.route('/api/swagger.json')
def swagger_json():
    return jsonify(get_openapi_spec())

@app.route('/api/docs')
def api_docs():
    return render_template('api_docs.html')

@app.route('/admin')
def admin_posts():
    query = Post.query.order_by(Post.create_time.desc())
    
    # 分页
    page = request.args.get('page', 1, type=int)
    per_page = 15
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    posts = pagination.items
    
    # admin_posts.html位于app/templates/admin/目录下
    return render_template('admin/admin_posts.html', posts=posts, pagination=pagination)

@app.route('/edit/<int:post_id>', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    try:
        post = Post.query.get_or_404(post_id)
        
        # 检查权限：只有帖子的作者才能编辑
        if post.user_id != current_user.id:
            flash('你没有权限编辑此信息', 'error')
            return redirect(url_for('admin_posts'))
        
        if request.method == 'POST':
            # 表单验证
            if not request.form.get('title'):
                flash('标题不能为空', 'error')
                return redirect(url_for('edit_post', post_id=post_id))
            
            if not request.form.get('content'):
                flash('内容不能为空', 'error')
                return redirect(url_for('edit_post', post_id=post_id))
                
            if not request.form.get('contact'):
                flash('联系方式不能为空', 'error')
                return redirect(url_for('edit_post', post_id=post_id))
                
            if not request.form.get('category'):
                flash('请选择分类', 'error')
                return redirect(url_for('edit_post', post_id=post_id))
            
            try:
                post.title = request.form['title']
                post.content = request.form['content']
                post.contact = request.form['contact']
                post.category = request.form['category']
                
                # 编辑后将状态设置为待审核
                post.status = 'pending'

                # 文件上传错误处理
                if 'image' in request.files:
                    image = request.files['image']
                    if image and image.filename:
                        # 检查文件扩展名
                        if not allowed_file(image.filename):
                            flash(f'不支持的文件格式，请上传 {", ".join(ALLOWED_EXTENSIONS)} 格式的图片', 'error')
                            return redirect(url_for('edit_post', post_id=post_id))
                        
                        # 检查文件大小
                        if len(image.read()) > app.config['MAX_CONTENT_LENGTH']:
                            flash(f'文件大小超过限制（最大 {app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)}MB）', 'error')
                            return redirect(url_for('edit_post', post_id=post_id))
                        
                        # 重置文件指针
                        image.seek(0)
                        
                        try:
                            # 删除旧图片
                            if post.image_filename:
                                try:
                                    os.remove(os.path.join(app.config['UPLOAD_FOLDER'], post.image_filename))
                                except OSError as e:
                                    print(f"Error deleting old image: {e}")
                                    # 继续处理，不中断流程
                            
                            filename = secure_filename(image.filename)
                            post.image_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
                            image.save(os.path.join(app.config['UPLOAD_FOLDER'], post.image_filename))
                        except Exception as e:
                            print(f"Error saving image: {str(e)}")
                            flash('图片保存失败，请重试', 'error')
                            return redirect(url_for('edit_post', post_id=post_id))

                # 处理额外数据
                extra_data = {}
                if post.category == '闲置转让':
                    extra_data['price'] = request.form.get('price')
                    extra_data['location'] = request.form.get('location')
                    extra_data['pickup_method'] = request.form.get('pickup_method')
                elif post.category == '学习拼团':
                    extra_data['gender_requirement'] = request.form.get('gender_requirement')
                elif post.category == '活动召集':
                    extra_data['activity_location'] = request.form.get('activity_location')
                    extra_data['activity_time'] = request.form.get('activity_time')
                
                post.extra_data = json.dumps(extra_data) if extra_data else None

                try:
                    db.session.commit()
                    flash('信息更新成功，等待审核！', 'success')
                    return redirect(url_for('detail', post_id=post.id))
                except Exception as e:
                    db.session.rollback()
                    print(f"Database error: {str(e)}")
                    flash('数据保存失败，请重试', 'error')
                    return redirect(url_for('edit_post', post_id=post_id))
                    
            except KeyError as e:
                print(f"Missing form field: {str(e)}")
                flash(f'表单缺少必要字段: {str(e)}', 'error')
                return redirect(url_for('edit_post', post_id=post_id))
                
        return render_template('edit_post.html', post=post)
    except Exception as e:
        print(f"Error editing post: {str(e)}")
        flash('编辑失败，请重试', 'error')
        return redirect(url_for('index'))

@app.route('/delete/<int:post_id>', methods=['GET', 'POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    
    # 检查权限：只有管理员或帖子所有者可以删除
    if not current_user.is_admin and post.user_id != current_user.id:
        flash('您没有权限删除此信息', 'error')
        return redirect(url_for('index'))
    
    # 保存帖子标题和用户ID用于通知
    post_title = post.title
    post_user_id = post.user_id
    
    # 删除帖子
    db.session.delete(post)
    db.session.commit()
    
    # 创建通知
    notification = Notification(
        user_id=post_user_id,
        title='信息删除通知',
        content=f'您发布的信息"{post_title}"已被删除',
        related_post_id=None  # 帖子已被删除，所以不关联
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('信息已删除！')
    
    # 检查请求来源以决定重定向到哪个页面
    referer = request.headers.get('Referer')
    if referer and 'my_posts' in referer:
        return redirect(url_for('my_posts'))
    else:
        return redirect(url_for('admin_posts'))

# 审核功能已移除
# 所有帖子默认为已批准状态

# 拒绝功能已移除
# 所有帖子默认为已批准状态

@app.route('/detail/<int:post_id>')
def detail(post_id):
    post = Post.query.get_or_404(post_id)
    # 创建一个新变量来存储解析后的JSON数据，而不是直接修改post.extra_data
    extra_data = None
    if post.extra_data:
        extra_data = json.loads(post.extra_data)
    
    # 获取评论列表
    comments = Comment.query.filter_by(post_id=post_id).order_by(Comment.create_time.desc()).all()
    
    # 获取作者信息
    author = User.query.get(post.user_id)
    
    # 获取推荐内容（同分类的其他帖子）
    recommended_posts = Post.query.filter(
        Post.id != post_id,
        Post.category == post.category,
        Post.status == 'approved'
    ).order_by(Post.create_time.desc()).limit(6).all()
    
    # 检查是否从后端管理页面来的
    back_source = request.args.get('back', '')
    if back_source == 'admin':
        # 如果是从后端来的，使用后端模板
        return render_template('admin_detail.html', post=post, author=author, extra_data=extra_data, comments=comments, recommended_posts=recommended_posts)
    else:
        # 否则使用前端模板
        return render_template('detail.html', post=post, author=author, extra_data=extra_data, comments=comments, recommended_posts=recommended_posts)

# 点赞功能
@app.route('/like/<int:post_id>', methods=['POST'])
@login_required
def like_post(post_id):
    post = Post.query.get_or_404(post_id)
    post.likes += 1
    db.session.commit()
    flash('点赞成功！', 'success')
    return redirect(url_for('detail', post_id=post_id))

# 删除评论功能
@app.route('/delete_comment/<int:comment_id>', methods=['POST'])
@login_required
def delete_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    
    # 检查是否有权限删除（评论者本人或管理员）
    if comment.user_id != current_user.id and not current_user.is_admin:
        flash('您没有权限删除此评论', 'error')
        return redirect(url_for('detail', post_id=comment.post_id))
    
    post_id = comment.post_id
    db.session.delete(comment)
    db.session.commit()
    flash('评论删除成功！', 'success')
    return redirect(url_for('detail', post_id=post_id))

# 评论功能
@app.route('/comment/<int:post_id>', methods=['POST'])
@login_required
def add_comment(post_id):
    content = request.form.get('content')
    if not content or len(content.strip()) == 0:
        flash('评论内容不能为空', 'error')
        return redirect(url_for('detail', post_id=post_id))
    
    if len(content) > 500:
        flash('评论内容不能超过500字', 'error')
        return redirect(url_for('detail', post_id=post_id))
    
    comment = Comment(
        content=content.strip(),
        post_id=post_id,
        user_id=current_user.id
    )
    db.session.add(comment)
    db.session.commit()
    flash('评论发表成功！', 'success')
    return redirect(url_for('detail', post_id=post_id))

# 私信功能
@app.route('/messages')
@login_required
def messages():
    # 获取所有与当前用户有私信往来的用户
    # 获取发送给当前用户的私信
    received_messages = db.session.query(
        Message.sender_id,
        db.func.max(Message.create_time).label('last_message_time')
    ).filter_by(receiver_id=current_user.id).group_by(Message.sender_id).subquery()
    
    # 获取当前用户发送的私信
    sent_messages = db.session.query(
        Message.receiver_id,
        db.func.max(Message.create_time).label('last_message_time')
    ).filter_by(sender_id=current_user.id).group_by(Message.receiver_id).subquery()
    
    # 合并并获取最新的对话
    conversations = db.session.query(
        User,
        db.func.coalesce(received_messages.c.last_message_time, sent_messages.c.last_message_time).label('last_message_time'),
        db.func.count(Message.id).filter(
            (Message.sender_id == User.id) &
            (Message.receiver_id == current_user.id) &
            (Message.is_read == False)
        ).label('unread_count')
    ).join(
        received_messages, User.id == received_messages.c.sender_id, isouter=True
    ).join(
        sent_messages, User.id == sent_messages.c.receiver_id, isouter=True
    ).join(
        Message, (Message.sender_id == User.id) | (Message.receiver_id == User.id)
    ).filter(
        (User.id != current_user.id) &
        ((received_messages.c.sender_id != None) | (sent_messages.c.receiver_id != None))
    ).group_by(User.id).order_by(db.desc('last_message_time')).all()
    
    # 获取完整的对话数据
    conversations_data = []
    for user, last_time, unread in conversations:
        # 获取最后一条消息
        last_message = Message.query.filter(
            ((Message.sender_id == current_user.id) & (Message.receiver_id == user.id)) |
            ((Message.sender_id == user.id) & (Message.receiver_id == current_user.id))
        ).order_by(Message.create_time.desc()).first()
        
        conversations_data.append({
            'user': user,
            'last_message': last_message,
            'unread': unread
        })
    
    return render_template('messages.html', conversations=conversations_data)

@app.route('/send_message', methods=['POST'])
@login_required
def send_message():
    receiver_id = request.form.get('receiver_id')
    content = request.form.get('content')
    
    if not receiver_id or not content:
        flash('请填写完整的私信信息', 'error')
        return redirect(url_for('messages'))
    
    try:
        receiver_id = int(receiver_id)
    except ValueError:
        flash('接收者ID无效', 'error')
        return redirect(url_for('messages'))
    
    if len(content.strip()) == 0:
        flash('私信内容不能为空', 'error')
        return redirect(url_for('messages'))
    
    if len(content) > 1000:
        flash('私信内容不能超过1000字', 'error')
        return redirect(url_for('messages'))
    
    # 检查接收者是否存在
    receiver = User.query.get(receiver_id)
    if not receiver:
        flash('接收者不存在', 'error')
        return redirect(url_for('messages'))
    
    message = Message(
        content=content.strip(),
        sender_id=current_user.id,
        receiver_id=receiver_id
    )
    db.session.add(message)
    db.session.commit()
    flash('私信发送成功！', 'success')
    return redirect(url_for('conversation', user_id=receiver_id))

@app.route('/conversation/<int:user_id>')
@login_required
def conversation(user_id):
    # 获取对话用户
    user = User.query.get_or_404(user_id)
    
    # 获取最近50条消息，按时间倒序排列
    messages = Message.query.filter(
        ((Message.sender_id == current_user.id) & (Message.receiver_id == user.id)) |
        ((Message.sender_id == user.id) & (Message.receiver_id == current_user.id))
    ).order_by(Message.create_time.desc()).limit(50).all()
    
    # 标记为已读
    Message.query.filter_by(
        sender_id=user.id,
        receiver_id=current_user.id,
        is_read=False
    ).update({'is_read': True})
    db.session.commit()
    
    # 获取所有对话，只统计对方发送给当前用户的未读消息数量
    conversations = db.session.query(
        User,
        db.func.max(Message.create_time).label('last_message_time'),
        db.func.count(Message.id).filter(
            (Message.sender_id == User.id) & 
            (Message.receiver_id == current_user.id) & 
            (Message.is_read == False)
        ).label('unread_count')
    ).join(
        Message, (Message.sender_id == User.id) | (Message.receiver_id == User.id)
    ).filter(
        (User.id != current_user.id) &
        ((Message.sender_id == current_user.id) | (Message.receiver_id == current_user.id))
    ).group_by(User.id).order_by(db.desc('last_message_time')).all()
    
    # 准备对话数据
    conversations_data = []
    for u, last_time, unread in conversations:
        last_message = Message.query.filter(
            ((Message.sender_id == current_user.id) & (Message.receiver_id == u.id)) |
            ((Message.sender_id == u.id) & (Message.receiver_id == current_user.id))
        ).order_by(Message.create_time.desc()).first()
        
        conversations_data.append({
            'user': u,
            'last_message': last_message,
            'unread': unread
        })
    
    # 移动端使用独立聊天界面模板
    ua = (request.user_agent.string or '')
    if ('Mobi' in ua) or ('Android' in ua) or ('iPhone' in ua):
        return render_template('conversation_mobile.html',
                               active_conversation={'user': user, 'messages': messages})

    return render_template('messages.html', 
                         conversations=conversations_data,
                         active_conversation={'user': user, 'messages': messages})

@app.route('/read_message/<int:msg_id>')
@login_required
def read_message(msg_id):
    message = Message.query.get_or_404(msg_id)
    
    # 检查是否是接收者
    if message.receiver_id != current_user.id:
        flash('您没有权限查看此私信', 'error')
        return redirect(url_for('messages'))
    
    # 标记为已读
    message.is_read = True
    db.session.commit()
    
    return redirect(url_for('conversation', user_id=message.sender_id))

@app.route('/delete_conversation/<int:user_id>', methods=['POST'])
@login_required
def delete_conversation(user_id):
    # 获取对话用户
    user = User.query.get_or_404(user_id)
    
    # 删除当前用户与指定用户之间的所有消息
    Message.query.filter(
        ((Message.sender_id == current_user.id) & (Message.receiver_id == user.id)) |
        ((Message.sender_id == user.id) & (Message.receiver_id == current_user.id))
    ).delete()
    
    db.session.commit()
    flash('聊天记录已删除', 'success')
    return redirect(url_for('messages'))

@app.route('/clear_conversation/<int:user_id>', methods=['POST'])
@login_required
def clear_conversation(user_id):
    # 获取对话用户
    user = User.query.get_or_404(user_id)
    
    # 清空当前用户与指定用户之间的所有消息（与删除功能相同）
    Message.query.filter(
        ((Message.sender_id == current_user.id) & (Message.receiver_id == user.id)) |
        ((Message.sender_id == user.id) & (Message.receiver_id == current_user.id))
    ).delete()
    
    db.session.commit()
    flash('聊天记录已清空', 'success')
    return redirect(url_for('conversation', user_id=user_id))

# 通知相关API
@app.route('/api/notifications', methods=['GET'])
@login_required
def get_notifications():
    # 获取当前用户的通知，按创建时间倒序排序
    notifications = Notification.query.filter_by(user_id=current_user.id)
    notifications = notifications.order_by(Notification.created_at.desc()).all()
    
    # 返回通知列表
    return jsonify([notification.to_dict() for notification in notifications])

@app.route('/api/notifications/unread', methods=['GET'])
@login_required
def get_unread_notifications():
    # 获取当前用户的未读通知数量
    unread_count = Notification.query.filter_by(
        user_id=current_user.id, 
        is_read=False
    ).count()
    
    return jsonify({'count': unread_count})

@app.route('/api/notifications/<int:notification_id>/read', methods=['POST'])
@login_required
def mark_notification_as_read(notification_id):
    # 标记通知为已读
    notification = Notification.query.get_or_404(notification_id)
    
    # 检查是否是当前用户的通知
    if notification.user_id != current_user.id:
        return jsonify({'error': '无权限操作'}), 403
    
    notification.is_read = True
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/notifications/read-all', methods=['POST'])
@login_required
def mark_all_notifications_as_read():
    # 标记所有通知为已读
    notifications = Notification.query.filter_by(
        user_id=current_user.id, 
        is_read=False
    ).all()
    
    for notification in notifications:
        notification.is_read = True
    
    db.session.commit()
    
    return jsonify({'success': True, 'count': len(notifications)})

@app.route('/api/notifications/<int:notification_id>', methods=['DELETE'])
@login_required
def delete_notification(notification_id):
    # 删除指定通知
    notification = Notification.query.get_or_404(notification_id)
    
    # 检查是否是当前用户的通知
    if notification.user_id != current_user.id:
        return jsonify({'error': '无权限操作'}), 403
    
    db.session.delete(notification)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/notifications', methods=['DELETE'])
@login_required
def delete_all_notifications():
    # 删除所有已读通知
    notifications = Notification.query.filter_by(
        user_id=current_user.id, 
        is_read=True
    ).all()
    
    deleted_count = len(notifications)
    for notification in notifications:
        db.session.delete(notification)
    
    db.session.commit()
    
    return jsonify({'success': True, 'count': deleted_count})

# 管理员用户管理路由
@app.route('/admin/users')
@login_required
def admin_users():
    # 检查是否为管理员（这里简单检查用户名是否为admin，实际应用中应使用更安全的方式）
    if current_user.username != 'admin':
        flash('您没有权限访问此页面', 'error')
        return redirect(url_for('index'))
    
    # 获取所有用户，按注册时间倒序排序
    query = User.query.order_by(User.created_at.desc())
    
    # 分页
    page = request.args.get('page', 1, type=int)
    per_page = 15
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    users = pagination.items
    
    # 为每个用户添加密码信息
    for user in users:
        # 显示明文密码
        user.display_password = user.plain_password if user.plain_password else '未设置'
    
    return render_template('admin_users.html', users=users, pagination=pagination)

@app.route('/admin/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def admin_edit_user(user_id):
    # 检查是否为管理员
    if current_user.username != 'admin':
        flash('您没有权限访问此页面', 'error')
        return redirect(url_for('index'))
    
    # 获取要编辑的用户
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        username = request.form.get('username')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # 检查用户名是否已存在（排除当前用户）
        existing_user = User.query.filter_by(username=username).first()
        if existing_user and existing_user.id != user.id:
            flash('用户名已被注册', 'error')
            return render_template('admin_edit_user.html', user=user)
        
        # 更新用户名
        user.username = username
        
        # 验证密码
        if new_password != confirm_password:
            flash('新密码与确认密码不匹配', 'error')
            return render_template('admin_edit_user.html', user=user)
        
        if len(new_password) < 6:
            flash('新密码长度至少为6位', 'error')
            return render_template('admin_edit_user.html', user=user)
        
        # 更新密码
        user.set_password(new_password)
        # 更新明文密码
        user.plain_password = new_password
        
        db.session.commit()
        flash('用户信息更新成功', 'success')
        return redirect(url_for('admin_users'))
    
    return render_template('admin_edit_user.html', user=user)

@app.route('/admin/users/<int:user_id>/delete')
@login_required
def admin_delete_user(user_id):
    # 检查是否为管理员
    if current_user.username != 'admin':
        flash('您没有权限访问此页面', 'error')
        return redirect(url_for('index'))
    
    # 获取要删除的用户
    user = User.query.get_or_404(user_id)
    
    # 防止删除管理员自己
    if user.id == current_user.id:
        flash('不能删除当前登录的管理员账户', 'error')
        return redirect(url_for('admin_users'))
    
    # 由于已经设置了级联删除，相关数据会自动删除
    # 包括：用户的所有帖子、评论、通知、消息等
    
    # 删除用户
    db.session.delete(user)
    db.session.commit()
    
    flash('用户删除成功', 'success')
    return redirect(url_for('admin_users'))

@app.route('/test_notifications')
@login_required
def test_notifications():
    # 测试通知系统的专用页面
    return render_template('test_notifications.html')

# 用户个人资料页面
@app.route('/profile')
@login_required
def user_profile():
    # 显示当前用户的个人资料
    return render_template('user_profile.html', user=current_user)

# 修改密码页面
@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # 验证当前密码
        if not current_user.check_password(current_password):
            flash('当前密码错误', 'error')
            return render_template('change_password.html')
        
        # 验证新密码
        if new_password != confirm_password:
            flash('新密码与确认密码不匹配', 'error')
            return render_template('change_password.html')
        
        if len(new_password) < 6:
            flash('新密码长度至少为6位', 'error')
            return render_template('change_password.html')
        
        # 更新密码
        current_user.set_password(new_password)
        # 更新明文密码
        current_user.plain_password = new_password
        db.session.commit()
        
        flash('密码修改成功', 'success')
        return redirect(url_for('user_profile'))
    
    return render_template('change_password.html')

# 我的发布页面
@app.route('/my_posts')
@login_required
def my_posts():
    # 获取当前用户的所有发布
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # 获取用户的帖子，包括待审核、已通过和被拒绝的
    posts = Post.query.filter_by(user_id=current_user.id)
    posts = posts.order_by(Post.create_time.desc())
    pagination = posts.paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('my_posts.html', posts=pagination.items, pagination=pagination)

# Vercel WSGI入口点
# 这是Vercel部署所必需的
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.wrappers import Response

# 为Vercel创建一个简单的WSGI应用
def application(environ, start_response):
    """Vercel WSGI入口点"""
    return app(environ, start_response)

# 兼容本地开发
if __name__ == '__main__':
    with app.app_context():
        print("Attempting to create database tables...")
        print(f"Tables before create_all: {db.metadata.tables.keys()}")
        db.create_all()
        
        # 确保通知表存在
        get_or_create_notification_table()
        
        print(f"Tables after create_all: {db.metadata.tables.keys()}")
        print("Database tables creation attempt finished.")
        
        # 添加一些模拟通知数据用于测试
        try:
            # 检查是否已有用户和帖子数据
            if User.query.count() > 0 and Post.query.count() > 0:
                # 为第一个用户添加一些模拟通知
                user = User.query.first()
                post = Post.query.first()
                
                # 检查是否已有通知数据
                if Notification.query.count() == 0:
                    # 添加模拟通知
                    notifications = [
                        Notification(
                            user_id=user.id,
                            title='信息审核通知',
                            content=f'您发布的信息"{post.title}"已通过审核',
                            is_read=False,
                            related_post_id=post.id
                        ),
                        Notification(
                            user_id=user.id,
                            title='系统通知',
                            content='校园信息通已更新至最新版本，新增多项功能',
                            is_read=False
                        ),
                        Notification(
                            user_id=user.id,
                            title='信息审核通知',
                            content='您发布的信息"英语学习小组"已通过审核',
                            is_read=True
                        )
                    ]
                    
                    db.session.add_all(notifications)
                    db.session.commit()
                    print("已添加模拟通知数据")
        except Exception as e:
            print(f"添加模拟数据时出错: {str(e)}")
    
    # 启动 Flask 调试服务器
    app.run(host="0.0.0.0", port=5000, debug=True)