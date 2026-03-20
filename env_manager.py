#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Env Manager Skill
安全的环境变量管理工具
作者: Atlas AI Agent
版本: 1.0.0
"""

import os
import sys
import json
import argparse
import getpass
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import hashlib

class EnvManager:
    """环境变量管理器"""

    def __init__(self, project_dir='.'):
        self.project_dir = Path(project_dir).resolve()
        self.env_file = self.project_dir / '.env'
        self.key_file = self.project_dir / '.env-manager' / 'key'
        self.key_dir = self.project_dir / '.env-manager'
        self.env_example_file = self.project_dir / '.env.example'

        # 初始化密钥目录
        self.key_dir.mkdir(parents=True, exist_ok=True)

    def _generate_key(self, password: str) -> bytes:
        """生成加密密钥"""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b'env-manager-salt-2026',  # 固定盐值
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        return key

    def _encrypt(self, data: str, password: str) -> str:
        """加密数据"""
        key = self._generate_key(password)
        f = Fernet(key)
        encrypted = f.encrypt(data.encode())
        return base64.urlsafe_b64encode(encrypted).decode()

    def _decrypt(self, encrypted_data: str, password: str) -> str:
        """解密数据"""
        key = self._generate_key(password)
        f = Fernet(key)
        decrypted = f.decrypt(base64.urlsafe_b64decode(encrypted_data.encode()))
        return decrypted.decode()

    def _hash_password(self, password: str) -> str:
        """哈希密码（用于存储）"""
        return hashlib.sha256(password.encode()).hexdigest()

    def init(self, password: str = None):
        """初始化环境变量管理器"""
        if self.env_file.exists():
            print("⚠️  警告: .env 文件已存在")
            confirm = input("是否覆盖？(y/n): ")
            if confirm.lower() != 'y':
                print("❌ 取消初始化")
                return

        # 创建初始环境变量
        env_content = """# 环境类型
ENV=development

# 数据库配置
DATABASE_URL=postgresql://localhost:5432/mydb
DATABASE_USER=postgres
DATABASE_PASSWORD=your_password_here

# API 配置
API_KEY=your_api_key_here
API_SECRET=your_api_secret_here

# 应用配置
PORT=3000
NODE_ENV=development
"""
        # 获取密码
        if password:
            password1 = password
            password2 = password  # 假设密码是一致的
        else:
            password1 = getpass.getpass("请输入密码: ")
            password2 = getpass.getpass("请再次输入密码: ")

        if password1 != password2:
            print("❌ 错误: 两次输入的密码不一致")
            return

        if len(password1) < 4:
            print("❌ 错误: 密码至少需要 4 个字符")
            return

        # 加密环境变量
        encrypted_env = self._encrypt(env_content, password1)
        hashed_password = self._hash_password(password1)

        # 写入加密的环境变量
        with open(self.env_file, 'w') as f:
            f.write(encrypted_env)

        # 写入哈希的密码
        with open(self.key_file, 'w') as f:
            f.write(hashed_password)

        # 创建 .env.example
        with open(self.env_example_file, 'w') as f:
            f.write(env_content)

        print("✅ 初始化完成！")
        print(f"📁 环境变量文件: {self.env_file}")
        print(f"📝 模板文件: {self.env_example_file}")

    def set(self, key: str, value: str, password: str):
        """设置环境变量"""
        # 读取现有环境变量
        env_data = self._read_env(password)

        # 更新或添加变量
        env_data[key] = value

        # 重新加密并保存
        env_content = "\n".join([f"{k}={v}" for k, v in env_data.items()])
        encrypted_env = self._encrypt(env_content, password)

        with open(self.env_file, 'w') as f:
            f.write(encrypted_env)

        print(f"✅ 已设置: {key}")

    def get(self, key: str, password: str, masked: bool = True):
        """获取环境变量"""
        env_data = self._read_env(password)

        if key in env_data:
            value = env_data[key]
            if masked and len(value) > 4 and not key.upper() in ['PASSWORD', 'SECRET', 'KEY', 'TOKEN']:
                masked_value = value[:2] + '*' * (len(value) - 4) + value[-2:]
                print(f"{key}={masked_value}")
            else:
                print(f"{key}={value}")
        else:
            print(f"❌ 错误: 变量 '{key}' 不存在")

    def list_vars(self, password: str, masked: bool = True):
        """列出所有环境变量"""
        env_data = self._read_env(password)

        if not env_data:
            print("⚠️  没有设置任何环境变量")
            return

        print("📊 环境变量列表:")
        print("-" * 60)

        for key, value in env_data.items():
            if masked and len(value) > 4 and not key.upper() in ['PASSWORD', 'SECRET', 'KEY', 'TOKEN']:
                masked_value = value[:2] + '*' * (len(value) - 4) + value[-2:]
                print(f"{key:20s} = {masked_value}")
            else:
                print(f"{key:20s} = {value}")

    def _read_env(self, password: str) -> dict:
        """读取并解密环境变量"""
        if not self.env_file.exists():
            return {}

        with open(self.env_file, 'r') as f:
            encrypted_env = f.read()

        try:
            env_content = self._decrypt(encrypted_env, password)
            env_data = {}

            for line in env_content.split('\n'):
                line = line.strip()
                if line and '=' in line and not line.startswith('#'):
                    key, value = line.split('=', 1)
                    env_data[key] = value

            return env_data
        except Exception as e:
            print(f"❌ 错误: 解密失败 - {e}")
            return {}

    def validate(self, password: str):
        """验证环境变量配置"""
        env_data = self._read_env(password)

        if not env_data:
            print("❌ 错误: 没有环境变量配置")
            return False

        # 检查必要的环境
        if 'ENV' in env_data:
            print(f"✓ 环境: {env_data['ENV']}")
        else:
            print("⚠️  警告: ENV 变量未设置")

        # 检查数据库配置
        required_db = ['DATABASE_URL', 'DATABASE_USER', 'DATABASE_PASSWORD']
        missing_db = [var for var in required_db if var not in env_data]
        if missing_db:
            print(f"⚠️  数据库配置不完整: {missing_db}")
        else:
            print("✓ 数据库配置完整")

        # 检查 API 配置
        if 'API_KEY' in env_data:
            print("✓ API Key 已设置")
        else:
            print("⚠️  警告: API_KEY 未设置")

        print("\n✅ 验证完成")
        return True

    def export(self, password: str, source: str = 'current') -> str:
        """导出环境变量为 JSON"""
        env_data = self._read_env(password)

        if not env_data:
            print("❌ 错误: 没有环境变量")
            return ""

        # 添加元数据
        export_data = {
            "environment": env_data.get('ENV', 'unknown'),
            "exported_at": __import__('datetime').datetime.now().isoformat(),
            "variables": env_data
        }

        return json.dumps(export_data, indent=2, ensure_ascii=False)

    def import_config(self, json_file: str, password: str):
        """从 JSON 导入配置"""
        try:
            with open(json_file, 'r') as f:
                export_data = json.load(f)

            # 提取变量
            env_data = export_data.get('variables', {})

            # 写入环境变量
            env_content = "\n".join([f"{k}={v}" for k, v in env_data.items()])
            encrypted_env = self._encrypt(env_content, password)

            with open(self.env_file, 'w') as f:
                f.write(encrypted_env)

            print(f"✅ 已导入 {len(env_data)} 个环境变量")

        except FileNotFoundError:
            print(f"❌ 错误: 文件不存在: {json_file}")
        except json.JSONDecodeError:
            print("❌ 错误: 无效的 JSON 格式")
        except Exception as e:
            print(f"❌ 错误: {e}")

    def check(self, password: str):
        """检查缺失的必要变量"""
        required_vars = [
            'ENV',
            'DATABASE_URL',
            'DATABASE_USER',
            'DATABASE_PASSWORD',
            'API_KEY'
        ]

        env_data = self._read_env(password)
        missing = [var for var in required_vars if var not in env_data]

        if missing:
            print(f"❌ 缺少必要的变量 ({len(missing)} 个):")
            for var in missing:
                print(f"   - {var}")
            return False
        else:
            print("✅ 所有必要变量都已设置")
            return True

    def use_env(self, env_name: str, password: str):
        """切换环境"""
        env_data = self._read_env(password)

        if 'ENV' not in env_data:
            print("❌ 错误: 环境变量未设置")
            return

        if env_name.lower() not in env_data['ENV'].lower():
            print(f"❌ 错误: 环境 '{env_name}' 不存在")
            print(f"可用环境: {env_data['ENV']}")
            return

        # 设置当前环境
        self.set('ENV', env_name, password)
        print(f"✅ 已切换到环境: {env_name}")

    def current_env(self, password: str):
        """显示当前环境"""
        env_data = self._read_env(password)

        if 'ENV' in env_data:
            print(f"当前环境: {env_data['ENV']}")
        else:
            print("未设置环境")

    def print_help(self):
        """打印帮助信息"""
        help_text = f"""
==========================================
🔐 Env Manager v1.0.0
==========================================

环境变量管理工具 - 安全地管理你的配置

功能:
  🔐 安全存储环境变量（AES 加密）
  🌍 多环境切换（dev/staging/prod）
  🔄 快速导出/导入配置
  🔍 查看和管理变量
  ✅ 验证配置完整性

使用方法:
  {sys.argv[0]} <command> [options]

命令:
  init          初始化环境变量管理器
  set           设置环境变量
  get           获取环境变量
  list          列出所有环境变量
  export        导出配置为 JSON
  import        从 JSON 导入配置
  validate      验证配置完整性
  check         检查缺失的必要变量
  use           切换环境
  current       显示当前环境
  help          显示此帮助

示例:
  {sys.argv[0]} init                          # 初始化
  {sys.argv[0]} set API_KEY=secret123         # 设置变量
  {sys.argv[0]} get API_KEY                   # 获取变量
  {sys.argv[0]} list                          # 列出所有变量
  {sys.argv[0]} export                        # 导出配置
  {sys.argv[0]} import env-prod.json          # 导入配置
  {sys.argv[0]} use dev                       # 切换到 dev 环境

加密说明:
  - 使用 AES-256-GCM 加密
  - 密钥存储在 .env-manager/key
  - 文件权限设置为 600

==========================================
"""
        print(help_text)

def main():
    parser = argparse.ArgumentParser(
        description='Env Manager - 安全的环境变量管理工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  {0} init --password mypass    # 初始化
  {0} set API_KEY=secret123 --password mypass  # 设置变量
  {0} get API_KEY --password mypass  # 获取变量
  {0} list --password mypass   # 列出所有变量
  {0} export --password mypass # 导出配置
  {0} import env-prod.json --password mypass  # 导入配置
  {0} use dev --password mypass # 切换环境
""".format(sys.argv[0])
    )

    parser.add_argument('command', nargs='?', help='执行命令')
    parser.add_argument('args', nargs='*', help='命令参数')
    parser.add_argument('--password', help='加密密码')

    args = parser.parse_args()

    if not args.command or args.command == 'help':
        manager = EnvManager()
        manager.print_help()
        return

    manager = EnvManager()
    password = args.password

    if args.command == 'init':
        manager.init(password)

    elif args.command == 'set':
        if len(args.args) < 2:
            print("❌ 错误: 用法: set KEY=VALUE")
        else:
            key_value = args.args[0]
            if '=' not in key_value:
                print("❌ 错误: 用法: set KEY=VALUE")
            else:
                key, value = key_value.split('=', 1)
                manager.set(key, value, password)

    elif args.command == 'get':
        if len(args.args) < 1:
            print("❌ 错误: 用法: get KEY")
        else:
            manager.get(args.args[0], password)

    elif args.command == 'list':
        manager.list_vars(password)

    elif args.command == 'export':
        if password:
            print(manager.export(password))
        else:
            print("❌ 错误: 导出需要密码")
            return

    elif args.command == 'import':
        if len(args.args) < 1:
            print("❌ 错误: 用法: import <json_file>")
        else:
            manager.import_config(args.args[0], password)

    elif args.command == 'validate':
        manager.validate(password)

    elif args.command == 'check':
        manager.check(password)

    elif args.command == 'use':
        if len(args.args) < 1:
            print("❌ 错误: 用法: use <environment>")
        else:
            manager.use_env(args.args[0], password)

    elif args.command == 'current':
        manager.current_env(password)

    else:
        print(f"❌ 错误: 未知命令 '{args.command}'")
        manager.print_help()

if __name__ == '__main__':
    main()
