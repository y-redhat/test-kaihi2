from flask import Flask, request, jsonify
from flask_cors import CORS
from storage import DataStorage
import hashlib
import time
import json

app = Flask(__name__)
CORS(app, origins=["*"])  # InfinityFreeからのアクセスを許可

# データストレージ初期化
data_store = DataStorage()

# 管理者パスワードハッシュ (abc131415)
ADMIN_HASH = hashlib.sha256("abc131415".encode()).hexdigest()

# === ユーザー管理エンドポイント ===
@app.route('/api/register', methods=['POST'])
def register_user():
    """ユーザー登録（IP記録）"""
    data = request.json
    peer_id = data.get('peer_id')
    room = data.get('room', 'general')
    
    if not peer_id:
        return jsonify({'error': 'peer_id required'}), 400
    
    # IPアドレス記録
    user_ip = request.remote_addr
    
    # ブラックリストチェック
    if data_store.is_ip_blacklisted(user_ip):
        return jsonify({'error': 'IP blacklisted'}), 403
    
    user_data = {
        'peer_id': peer_id,
        'ip': user_ip,
        'room': room,
        'join_time': time.time(),
        'last_active': time.time(),
        'is_premium': data_store.is_premium_user(peer_id),
        'user_agent': request.headers.get('User-Agent', '')
    }
    
    data_store.add_active_user(peer_id, user_data)
    return jsonify({
        'status': 'registered',
        'peer_id': peer_id,
        'is_premium': user_data['is_premium']
    })

@app.route('/api/active-users', methods=['GET'])
def get_active_users():
    """アクティブユーザー一覧取得"""
    users = data_store.get_active_users()
    
    # フィルタリング（管理者のみ全情報、一般は制限）
    filtered_users = {}
    for peer_id, info in users.items():
        filtered_users[peer_id] = {
            'room': info['room'],
            'is_premium': info['is_premium'],
            'active_since': info['join_time']
        }
    
    return jsonify({'users': filtered_users})

@app.route('/api/user/<peer_id>', methods=['GET'])
def get_user_info(peer_id):
    """特定ユーザー情報取得"""
    user_info = data_store.get_user(peer_id)
    if not user_info:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({'user': user_info})

# === 管理者機能エンドポイント ===
@app.route('/api/admin/verify', methods=['POST'])
def verify_admin():
    """管理者認証"""
    data = request.json
    password = data.get('password', '')
    
    if hashlib.sha256(password.encode()).hexdigest() == ADMIN_HASH:
        # 管理者トークン生成
        admin_token = hashlib.sha256(f"{password}{time.time()}".encode()).hexdigest()
        data_store.add_admin_session(admin_token)
        return jsonify({'status': 'authenticated', 'token': admin_token})
    
    return jsonify({'error': 'Invalid password'}), 401

@app.route('/api/admin/command', methods=['POST'])
def admin_command():
    """管理者コマンド実行"""
    # トークン検証
    admin_token = request.headers.get('X-Admin-Token')
    if not data_store.is_valid_admin_token(admin_token):
        return jsonify({'error': 'Invalid admin token'}), 401
    
    data = request.json
    command = data.get('command')
    
    # コマンド実行
    if command == 'force_disconnect':
        peer_id = data.get('peer_id')
        if data_store.remove_user(peer_id):
            return jsonify({'status': f'User {peer_id} disconnected'})
    
    elif command == 'send_as_user':
        target_peer = data.get('target_peer', 'all')
        message = data.get('message')
        # 実際にはWebSocketなどで送信
        return jsonify({'status': f'Message sent to {target_peer}'})
    
    elif command == 'manage_blacklist':
        action = data.get('action')  # 'add' or 'remove'
        ip = data.get('ip')
        if action == 'add':
            data_store.add_to_blacklist(ip)
        elif action == 'remove':
            data_store.remove_from_blacklist(ip)
        return jsonify({'status': f'Blacklist updated for {ip}'})
    
    elif command == 'manage_premium':
        action = data.get('action')  # 'grant' or 'revoke'
        peer_id = data.get('peer_id')
        if action == 'grant':
            data_store.grant_premium(peer_id)
        elif action == 'revoke':
            data_store.revoke_premium(peer_id)
        return jsonify({'status': f'Premium {action}ed for {peer_id}'})
    
    elif command == 'get_detailed_info':
        # 詳細情報取得（IPなど）
        users = data_store.get_active_users()
        detailed_users = []
        for peer_id, info in users.items():
            detailed_users.append({
                'peer_id': peer_id,
                'ip': info['ip'],
                'room': info['room'],
                'is_premium': info['is_premium'],
                'user_agent': info['user_agent'],
                'join_time': info['join_time']
            })
        return jsonify({'users': detailed_users})
    
    return jsonify({'error': 'Unknown command'}), 400

# === 掲示板機能エンドポイント ===
@app.route('/api/bulletin/rooms', methods=['GET'])
def get_public_rooms():
    """公開ルーム一覧取得"""
    rooms = data_store.get_public_rooms()
    return jsonify({'rooms': rooms})

@app.route('/api/bulletin/posts/<room>', methods=['GET'])
def get_room_posts(room):
    """ルームの掲示板投稿取得"""
    posts = data_store.get_room_posts(room)
    return jsonify({'room': room, 'posts': posts})

@app.route('/api/bulletin/post', methods=['POST'])
def create_post():
    """掲示板投稿作成"""
    data = request.json
    room = data.get('room')
    author = data.get('author')
    content = data.get('content')
    
    if not all([room, author, content]):
        return jsonify({'error': 'Missing parameters'}), 400
    
    post_id = data_store.add_room_post(room, author, content)
    return jsonify({'status': 'posted', 'post_id': post_id})

# === プレミアム機能エンドポイント ===
@app.route('/api/premium/features', methods=['GET'])
def get_premium_features():
    """プレミアム機能一覧"""
    features = {
        'custom_theme': True,
        'file_sharing': True,
        'priority_connection': True,
        'room_creation': True,
        'advanced_stats': True,
        'no_ads': True
    }
    return jsonify({'features': features})

@app.route('/api/premium/check/<peer_id>', methods=['GET'])
def check_premium(peer_id):
    """プレミアムステータス確認"""
    is_premium = data_store.is_premium_user(peer_id)
    return jsonify({'peer_id': peer_id, 'is_premium': is_premium})

# === ヘルスチェック ===
@app.route('/api/health', methods=['GET'])
def health_check():
    """サーバー状態確認（Renderスリープ対策不要）"""
    return jsonify({
        'status': 'online',
        'timestamp': time.time(),
        'active_users': len(data_store.active_users),
        'premium_users': len(data_store.premium_users)
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000, debug=True)
