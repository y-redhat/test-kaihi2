import json
import os
import time
from datetime import datetime

class DataStorage:
    def __init__(self, data_file='data.json'):
        self.data_file = data_file
        self.active_users = {}  # アクティブユーザー（メモリ）
        self.admin_sessions = set()  # 管理者セッション
        self.load_data()
    
    def load_data(self):
        """永続データ読み込み"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r') as f:
                    data = json.load(f)
                    self.premium_users = set(data.get('premium_users', []))
                    self.ip_blacklist = set(data.get('ip_blacklist', []))
                    self.public_rooms = data.get('public_rooms', {
                        'general': '🏠 一般ルーム',
                        'premium': '⭐ プレミアム専用',
                        'gaming': '🎮 ゲーム',
                        'tech': '💻 技術討論'
                    })
                    self.room_posts = data.get('room_posts', {})
            except:
                self.reset_data()
        else:
            self.reset_data()
    
    def reset_data(self):
        """デフォルトデータ"""
        self.premium_users = {'dev-user-1', 'dev-user-2'}  # 開発協力者
        self.ip_blacklist = set()
        self.public_rooms = {
            'general': '🏠 一般ルーム',
            'premium': '⭐ プレミアム専用',
            'gaming': '🎮 ゲーム',
            'tech': '💻 技術討論'
        }
        self.room_posts = {
            'general': [
                {'id': 1, 'author': 'システム', 'content': '一般ルームへようこそ！', 'time': time.time()}
            ]
        }
        self.save_data()
    
    def save_data(self):
        """データ永続化"""
        data = {
            'premium_users': list(self.premium_users),
            'ip_blacklist': list(self.ip_blacklist),
            'public_rooms': self.public_rooms,
            'room_posts': self.room_posts,
            'last_updated': datetime.now().isoformat()
        }
        try:
            with open(self.data_file, 'w') as f:
                json.dump(data, f, indent=2)
        except:
            pass  # 無料プランでの書き込み制限を考慮
    
    # === ユーザー管理 ===
    def add_active_user(self, peer_id, user_info):
        self.active_users[peer_id] = user_info
    
    def remove_user(self, peer_id):
        return bool(self.active_users.pop(peer_id, None))
    
    def get_user(self, peer_id):
        return self.active_users.get(peer_id)
    
    def get_active_users(self):
        # 古いユーザーをクリーンアップ（30分以上非アクティブ）
        current_time = time.time()
        expired_users = []
        for peer_id, info in self.active_users.items():
            if current_time - info.get('last_active', 0) > 1800:  # 30分
                expired_users.append(peer_id)
        
        for peer_id in expired_users:
            del self.active_users[peer_id]
        
        return self.active_users
    
    # === 管理者機能 ===
    def add_admin_session(self, token):
        self.admin_sessions.add(token)
    
    def is_valid_admin_token(self, token):
        return token in self.admin_sessions
    
    # === ブラックリスト ===
    def add_to_blacklist(self, ip):
        self.ip_blacklist.add(ip)
        self.save_data()
    
    def remove_from_blacklist(self, ip):
        self.ip_blacklist.discard(ip)
        self.save_data()
    
    def is_ip_blacklisted(self, ip):
        return ip in self.ip_blacklist
    
    # === プレミアム機能 ===
    def grant_premium(self, peer_id):
        self.premium_users.add(peer_id)
        self.save_data()
    
    def revoke_premium(self, peer_id):
        self.premium_users.discard(peer_id)
        self.save_data()
    
    def is_premium_user(self, peer_id):
        return peer_id in self.premium_users
    
    # === 掲示板機能 ===
    def get_public_rooms(self):
        return self.public_rooms
    
    def get_room_posts(self, room):
        return self.room_posts.get(room, [])
    
    def add_room_post(self, room, author, content):
        if room not in self.room_posts:
            self.room_posts[room] = []
        
        post_id = len(self.room_posts[room]) + 1
        post = {
            'id': post_id,
            'author': author,
            'content': content,
            'time': time.time()
        }
        self.room_posts[room].append(post)
        self.save_data()
        return post_id
