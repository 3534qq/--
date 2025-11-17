import os
import sqlite3
import shutil
import datetime
import threading
import time
from pathlib import Path

class DatabaseManager:
    def __init__(self, db_path, backup_dir=None):
        """初始化数据库管理器"""
        self.db_path = db_path
        self.is_vercel = os.environ.get('VERCEL') is not None
        
        # Vercel环境中不使用SQLite备份功能
        if self.is_vercel:
            print("Vercel环境检测到，禁用SQLite备份功能")
            self.backup_dir = None
            self.last_backup_time = 0
            self.backup_interval = 0
            self.max_backups = 0
            return
        
        # 本地环境的备份配置
        self.backup_dir = backup_dir or os.path.join(os.path.dirname(db_path), 'backups')
        
        # 确保备份目录存在
        os.makedirs(self.backup_dir, exist_ok=True)
        
        # 记录最后备份时间
        self.last_backup_time = 0
        
        # 备份间隔（秒）- 默认30分钟
        self.backup_interval = 30 * 60
        
        # 最大备份数量
        self.max_backups = 10
        
        # 启动自动备份线程
        self._start_auto_backup()
    
    def check_integrity(self):
        """检查数据库完整性"""
        # Vercel环境使用PostgreSQL，不需要SQLite完整性检查
        if self.is_vercel:
            return True
            
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("PRAGMA integrity_check")
            result = cursor.fetchone()
            conn.close()
            
            return result and result[0] == 'ok'
        except Exception as e:
            print(f"数据库完整性检查失败: {e}")
            return False
    
    def backup(self, force=False):
        """创建数据库备份"""
        # Vercel环境不执行备份
        if self.is_vercel:
            return False
            
        current_time = time.time()
        
        # 如果不是强制备份，且距离上次备份时间太短，则跳过
        if not force and (current_time - self.last_backup_time) < self.backup_interval:
            return False
        
        try:
            # 生成带时间戳的备份文件名
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f"campus_board_{timestamp}.db"
            backup_path = os.path.join(self.backup_dir, backup_filename)
            
            # 确保数据库没有被锁定
            self._ensure_db_not_locked()
            
            # 复制数据库文件
            shutil.copy2(self.db_path, backup_path)
            
            # 更新最后备份时间
            self.last_backup_time = current_time
            
            print(f"数据库备份成功: {backup_filename}")
            
            # 清理旧备份
            self._cleanup_old_backups()
            
            return True
        except Exception as e:
            print(f"数据库备份失败: {e}")
            return False
    
    def restore_latest(self):
        """从最近的备份恢复数据库"""
        # Vercel环境不支持恢复
        if self.is_vercel:
            print("Vercel环境不支持从备份恢复")
            return False
            
        try:
            # 获取所有备份文件并按时间排序
            backup_files = [f for f in os.listdir(self.backup_dir) if f.startswith('campus_board_') and f.endswith('.db')]
            
            if not backup_files:
                print("没有找到备份文件")
                return False
            
            # 按文件名中的时间戳排序，最新的在前面
            backup_files.sort(reverse=True, key=lambda x: x[13:23])
            
            # 获取最新的备份文件
            latest_backup = os.path.join(self.backup_dir, backup_files[0])
            
            # 确保数据库没有被锁定
            self._ensure_db_not_locked()
            
            # 创建当前数据库的备份
            old_db_backup = f"{self.db_path}.pre_restore_backup"
            if os.path.exists(self.db_path):
                shutil.copy2(self.db_path, old_db_backup)
                print(f"已创建恢复前的数据库备份: {old_db_backup}")
            
            # 恢复数据库
            shutil.copy2(latest_backup, self.db_path)
            
            print(f"数据库已从备份恢复: {backup_files[0]}")
            return True
        except Exception as e:
            print(f"数据库恢复失败: {e}")
            return False
    
    def _ensure_db_not_locked(self):
        """确保数据库没有被锁定"""
        # Vercel环境跳过
        if self.is_vercel:
            return
            
        # 尝试以只读模式打开数据库
        try:
            conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
            conn.close()
        except Exception as e:
            print(f"警告: 数据库可能被锁定 - {e}")
    
    def _cleanup_old_backups(self):
        """清理旧的备份文件"""
        # Vercel环境跳过
        if self.is_vercel:
            return
            
        try:
            backup_files = [f for f in os.listdir(self.backup_dir) if f.startswith('campus_board_') and f.endswith('.db')]
            
            if len(backup_files) > self.max_backups:
                # 按时间戳排序，最旧的在前面
                backup_files.sort(key=lambda x: x[13:23])
                
                # 删除超出数量的旧备份
                files_to_delete = backup_files[:len(backup_files) - self.max_backups]
                for file_name in files_to_delete:
                    file_path = os.path.join(self.backup_dir, file_name)
                    os.remove(file_path)
                    print(f"已删除旧备份: {file_name}")
        except Exception as e:
            print(f"清理旧备份时出错: {e}")
    
    def _start_auto_backup(self):
        """启动自动备份线程"""
        # Vercel环境不启动自动备份
        if self.is_vercel:
            return
            
        def auto_backup_thread():
            while True:
                try:
                    self.backup()
                except Exception as e:
                    print(f"自动备份线程出错: {e}")
                
                # 等待指定的间隔时间
                time.sleep(min(60, self.backup_interval))
        
        # 创建并启动后台线程
        thread = threading.Thread(target=auto_backup_thread, daemon=True)
        thread.start()

# 提供简单的函数接口供应用程序使用
def init_db_manager(app=None):
    """初始化数据库管理器"""
    is_vercel = os.environ.get('VERCEL') is not None
    
    if is_vercel:
        # Vercel环境使用PostgreSQL，不需要SQLite管理器
        print("Vercel环境，跳过SQLite数据库管理器初始化")
        return None
    
    if app:
        db_path = os.path.join(app.config.get('BASE_DIR', os.path.abspath(os.path.dirname(__file__))), 
                              'instance', 'campus_board.db')
    else:
        # 如果没有提供app，使用默认路径
        db_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'instance', 'campus_board.db')
    
    # 创建数据库管理器
    db_manager = DatabaseManager(db_path)
    
    # 检查数据库完整性
    if not db_manager.check_integrity():
        print("警告: 数据库完整性检查失败，尝试从备份恢复...")
        if db_manager.restore_latest():
            print("数据库恢复成功")
        else:
            print("错误: 无法从备份恢复数据库，可能需要创建新的数据库")
    
    # 创建初始备份
    db_manager.backup(force=True)
    
    return db_manager

if __name__ == '__main__':
    # 如果直接运行此脚本，进行数据库检查和备份
    db_manager = init_db_manager()
    if db_manager:
        print("数据库管理器已启动")
        print(f"数据库路径: {db_manager.db_path}")
        print(f"备份目录: {db_manager.backup_dir}")
        print(f"数据库完整性: {'良好' if db_manager.check_integrity() else '损坏'}")
    else:
        print("Vercel环境，数据库管理器未启动")