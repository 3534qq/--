# 🔧 Vercel部署问题解决方案

## ❌ 当前问题
遇到以下错误：
1. "The specified token is not valid"
2. "FetchError: request to https://vercel.com/.well-known/openid-configuration failed, reason: read ECONNRESET"

## 🛠️ 解决方案

### 方案1: 检查网络连接
```bash
# 测试网络连接
ping vercel.com
curl -I https://vercel.com
```

### 方案2: 清除Vercel缓存
```bash
# 清除本地Vercel配置
vercel logout
rm -rf ~/.vercel
rm -rf .vercel
```

### 方案3: 使用代理或VPN
如果网络环境受限，尝试：
- 开启VPN
- 使用网络代理
- 切换网络环境

### 方案4: 通过浏览器部署（推荐）

#### 步骤1: 访问Vercel控制台
1. 打开浏览器访问：https://vercel.com
2. 使用GitHub、GitLab或邮箱注册/登录

#### 步骤2: 创建新项目
1. 点击 "Add New..." → "Project"
2. 选择 "Import Git Repository"
3. 如果项目不在GitHub上，可以：
   - 将项目推送到GitHub
   - 或使用 "Browse" 上传本地文件

#### 步骤3: 配置项目设置
```
Project Name: campus-board
Framework Preset: Python
Build Command: pip install -r requirements.txt
Output Directory: .
Install Command: pip install -r requirements.txt
```

#### 步骤4: 设置环境变量
在项目设置中添加：
```
SECRET_KEY=your-secret-key-here
DATABASE_URL=postgresql://username:password@host:port/database
```

### 方案5: 使用GitHub部署（最简单）

#### 步骤1: 推送项目到GitHub
```bash
# 初始化Git仓库
git init
git add .
git commit -m "Initial commit"

# 创建GitHub仓库后
git remote add origin https://github.com/yourusername/campus-board.git
git push -u origin main
```

#### 步骤2: 在Vercel中导入
1. 访问 https://vercel.com
2. 点击 "Add New..." → "Project"
3. 选择GitHub仓库
4. Vercel会自动检测Python项目并配置

## 📋 部署前检查清单

确保以下文件已正确配置：

### ✅ vercel.json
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

### ✅ requirements.txt
确保包含：
- Flask
- Flask-SQLAlchemy
- Flask-Login
- gunicorn
- psycopg2-binary

### ✅ app.py
确保文件末尾有：
```python
if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)

# Vercel WSGI入口点
application = app
```

## 🎯 推荐方案

**最简单的部署方式：**
1. 将项目推送到GitHub
2. 在Vercel控制台导入GitHub仓库
3. 设置环境变量
4. 自动部署完成

这样可以避免本地网络问题，且部署过程更稳定可靠！

---

您的项目配置已经100%完成，只需要选择合适的部署方式即可！🚀