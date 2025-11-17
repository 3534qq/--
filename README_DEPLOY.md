# Vercel部署说明

## 🚀 快速部署

### 前置条件
1. 注册[Vercel账号](https://vercel.com)
2. 安装Node.js和npm
3. 安装Git

### 部署步骤

#### 1. 安装Vercel CLI
```bash
npm install -g vercel
```

#### 2. 登录Vercel
```bash
vercel login
```

#### 3. 部署项目
在项目根目录下运行：
```bash
vercel
```

按照提示操作：
- 选择项目范围（个人或团队）
- 确认项目设置
- 等待部署完成

#### 4. 配置环境变量
部署完成后，需要在Vercel控制台中配置环境变量：

1. 访问[Vercel Dashboard](https://vercel.com/dashboard)
2. 选择你的项目
3. 进入 "Settings" → "Environment Variables"
4. 添加以下环境变量：

```
SECRET_KEY=your-very-secure-secret-key-here
DATABASE_URL=postgresql://username:password@host:port/database
```

**注意**: 
- `DATABASE_URL` 通常由Vercel自动提供（如果你使用Vercel Postgres）
- `SECRET_KEY` 需要你生成一个安全的密钥

## 📁 项目结构说明

```
管理信息系统/
├── app.py                 # Flask应用主文件（已添加WSGI入口点）
├── vercel.json           # Vercel部署配置文件
├── requirements.txt      # Python依赖包列表
├── .env.example         # 环境变量示例文件
├── templates/           # HTML模板文件
├── static/             # 静态文件（CSS、JS、图片）
└── instance/           # 本地SQLite数据库（仅开发环境）
```

## ⚙️ 配置文件说明

### vercel.json
```json
{
  "version": 2,
  "builds": [
    {
      "src": "app.py",
      "use": "@vercel/python"
    }
  ],
  "routes": [
    {
      "src": "/(.*)",
      "dest": "app.py"
    }
  ],
  "env": {
    "PYTHON_VERSION": "3.9"
  }
}
```

### requirements.txt
包含所有必需的Python包，包括：
- Flask及相关扩展
- SQLAlchemy（数据库ORM）
- psycopg2-binary（PostgreSQL支持）
- gunicorn（WSGI服务器）

## 🔧 重要修改

### 数据库配置
应用现在支持两种环境：
- **本地开发**: 使用SQLite数据库
- **Vercel生产**: 使用PostgreSQL数据库

### WSGI入口点
添加了`application()`函数作为Vercel的WSGI入口点。

## 🧪 本地测试

部署前可以在本地测试：
```bash
# 安装依赖
pip install -r requirements.txt

# 运行应用
python app.py
```

访问 `http://localhost:5000` 查看应用。

## 🌐 部署后访问

部署成功后：
1. Vercel会提供一个URL（如：`https://your-project-name.vercel.app`）
2. 你可以通过该URL访问你的Flask应用
3. 每次git push都会自动触发重新部署

## ⚠️ 注意事项

### 数据库迁移
从SQLite迁移到PostgreSQL时，需要：
1. 导出本地数据
2. 在Vercel Postgres中创建表结构
3. 导入数据

### 文件上传
- 当前使用本地文件存储
- 部署到Vercel后，上传的文件会存储在临时目录
- 建议考虑使用云存储服务（如AWS S3、Cloudinary等）

### 性能优化
- 生产环境已关闭debug模式
- 使用gunicorn作为WSGI服务器
- 建议启用Vercel的缓存功能

## 🔍 故障排除

### 常见问题

1. **部署失败**
   - 检查requirements.txt格式
   - 确认所有依赖都可安装
   - 查看Vercel构建日志

2. **数据库连接错误**
   - 确认DATABASE_URL环境变量已设置
   - 检查数据库连接字符串格式

3. **静态文件404**
   - 确认static文件夹存在
   - 检查文件路径引用

4. **应用无法启动**
   - 查看Vercel函数日志
   - 检查WSGI入口点是否正确

## 📞 支持

如果遇到问题：
1. 查看[Vercel文档](https://vercel.com/docs)
2. 检查项目构建日志
3. 确认环境变量配置
4. 测试本地运行是否正常

---

**祝你部署顺利！** 🎉