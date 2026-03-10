import os
import sys
from pathlib import Path

# 将 backend 目录添加到 Python 路径
backend_path = Path(__file__).parent
sys.path.insert(0, str(backend_path))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# 确保导入所有模型，以便它们注册到 Base.metadata
from models import *
from database import Base

# 加载环境变量
load_dotenv()

# 获取数据库 URL
database_url = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/squirrel"
)
# 使用同步驱动
sync_database_url = database_url.replace('+asyncpg', '')

# 创建同步引擎
engine = create_engine(sync_database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def reset_database():
    """重置数据库 - 删除所有表并重新创建"""
    try:
        # 创建会话
        with SessionLocal() as session:
            # 获取所有表名
            print("获取所有表名...")
            result = session.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"))
            tables = [row[0] for row in result.fetchall()]
            
            if tables:
                print(f"当前数据库中的表: {tables}")
                
                # 禁用外键约束
                print("禁用外键约束...")
                session.execute(text("SET session_replication_role = 'replica'"))
                session.commit()
                
                # 删除所有表
                print("删除所有表...")
                for table in tables:
                    session.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
                session.commit()
                
                # 启用外键约束
                print("启用外键约束...")
                session.execute(text("SET session_replication_role = 'origin'"))
                session.commit()
                
                print("所有表已成功删除")
            else:
                print("数据库中没有表")
        
        # 重新创建所有表
        print("正在重新创建所有表...")
        Base.metadata.create_all(bind=engine)
        print("所有表已成功创建")
        
        print("数据库重置完成")
        
    except Exception as e:
        print(f"重置过程中发生错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    reset_database()
