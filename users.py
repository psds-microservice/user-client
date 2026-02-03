# users.py
import json
import os
import hashlib


class UserManager:
    def __init__(self, users_file="users.json"):
        self.users_file = users_file
        self.users = {}
        self.current_user = None
        self.load_users()

    def load_users(self):
        """Загружает пользователей из файла"""
        if os.path.exists(self.users_file):
            try:
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    self.users = json.load(f)
            except:
                self.users = {}
        else:
            # Создаем несколько тестовых пользователей
            self.users = {
                "user1": {
                    "password": self.hash_password("password123"),
                    "name": "Иван Петров",
                    "role": "оператор",
                    "camera_id": "cam001"
                },
                "user2": {
                    "password": self.hash_password("qwerty456"),
                    "name": "Мария Сидорова",
                    "role": "администратор",
                    "camera_id": "cam002"
                },
                "user3": {
                    "password": self.hash_password("test789"),
                    "name": "Алексей Иванов",
                    "role": "наблюдатель",
                    "camera_id": "cam003"
                }
            }
            self.save_users()

    def save_users(self):
        """Сохраняет пользователей в файл"""
        with open(self.users_file, 'w', encoding='utf-8') as f:
            json.dump(self.users, f, ensure_ascii=False, indent=2)

    def hash_password(self, password):
        """Хэширует пароль"""
        return hashlib.sha256(password.encode()).hexdigest()

    def authenticate(self, username, password):
        """Аутентификация пользователя"""
        if username in self.users:
            if self.users[username]["password"] == self.hash_password(password):
                self.current_user = {
                    "username": username,
                    **self.users[username]
                }
                return True
        return False

    def logout(self):
        """Выход пользователя"""
        self.current_user = None

    def get_current_user(self):
        """Возвращает текущего пользователя"""
        return self.current_user

    def get_user_info(self):
        """Возвращает информацию о текущем пользователе для отправки на сервер"""
        if self.current_user:
            return {
                "user_id": self.current_user["username"],
                "user_name": self.current_user["name"],
                "user_role": self.current_user["role"],
                "camera_id": self.current_user.get("camera_id", ""),
                "session_start": self.current_user.get("session_start", "")
            }
        return None

    def add_user(self, username, password, name, role, camera_id=""):
        """Добавляет нового пользователя"""
        if username not in self.users:
            self.users[username] = {
                "password": self.hash_password(password),
                "name": name,
                "role": role,
                "camera_id": camera_id
            }
            self.save_users()
            return True
        return False