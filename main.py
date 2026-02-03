import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import threading
import time
import os
from datetime import datetime
import requests
import base64
from PIL import Image, ImageTk
import sys
import json


class UserManager:
    """Менеджер пользователей"""

    def __init__(self):
        self.users = {}
        self.current_user_id = None
        self.load_users()

    def load_users(self):
        """Загружает пользователей"""
        self.users = {
            "user_001": {
                "id": "user_001",
                "name": "Иван Петров (Камера 1)"
            },
            "user_002": {
                "id": "user_002",
                "name": "Мария Сидорова (Камера 2)"
            },
            "user_003": {
                "id": "user_003",
                "name": "Алексей Иванов (Камера 3)"
            },
            "user_004": {
                "id": "user_004",
                "name": "Екатерина Смирнова (Камера 4)"
            },
            "user_005": {
                "id": "user_005",
                "name": "Дмитрий Козлов (Камера 5)"
            }
        }

    def get_user_list(self):
        """Возвращает список пользователей для выбора"""
        return [(uid, user["name"]) for uid, user in self.users.items()]

    def get_user_info(self, user_id):
        """Получает информацию о пользователе по ID"""
        return self.users.get(user_id)

    def set_current_user(self, user_id):
        """Устанавливает текущего пользователя"""
        self.current_user_id = user_id
        return self.get_user_info(user_id)

    def get_current_user(self):
        """Возвращает текущего пользователя"""
        if self.current_user_id:
            return self.users.get(self.current_user_id)
        return None

    def get_current_user_id(self):
        """Возвращает только ID текущего пользователя"""
        return self.current_user_id


class APIClient:
    """Клиент для работы с API сервера"""

    def __init__(self, base_url="http://localhost:8080"):
        self.base_url = base_url
        self.stream_id = None
        self.headers = {"Content-Type": "application/json"}

    def check_health(self):
        """Проверяет здоровье сервера"""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=3)
            return response.status_code == 200
        except:
            return False

    def get_endpoints(self):
        """Получает список доступных эндпоинтов"""
        try:
            response = requests.get(f"{self.base_url}/api/v1/test/endpoints", timeout=3)
            return response.json() if response.status_code == 200 else {}
        except:
            return {}

    def start_stream(self, client_id, user_id, camera_name):
        """Начинает стрим и получает stream_id"""
        try:
            payload = {
                "client_id": client_id,
                "user_id": user_id,
                "camera_name": camera_name,
                "filename": f"recording_{int(time.time())}.mp4"
            }

            response = requests.post(
                f"{self.base_url}/api/v1/video/start",
                json=payload,
                headers=self.headers,
                timeout=5
            )

            if response.status_code == 200:
                data = response.json()
                self.stream_id = data.get("stream_id")
                return {"success": True, "stream_id": self.stream_id, "data": data}
            else:
                return {"success": False, "error": f"Status: {response.status_code}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_frame(self, stream_id, client_id, frame_data, width=640, height=480):
        """Отправляет кадр на сервер"""
        try:
            # Если stream_id не предоставлен, используем сохраненный
            if stream_id is None:
                stream_id = self.stream_id

            payload = {
                "stream_id": stream_id,
                "client_id": client_id,
                "frame": {
                    "frame_data": frame_data,
                    "timestamp": int(time.time() * 1000),
                    "width": width,
                    "height": height,
                    "format": "jpeg"
                }
            }

            response = requests.post(
                f"{self.base_url}/api/v1/video/frame",
                json=payload,
                headers=self.headers,
                timeout=3
            )

            if response.status_code == 200:
                return {"success": True, "data": response.json()}
            else:
                return {"success": False, "error": f"Status: {response.status_code}", "response": response.text}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def stop_stream(self, stream_id, client_id, filename="recording.mp4", file_size=0):
        """Останавливает стрим"""
        try:
            payload = {
                "stream_id": stream_id,
                "client_id": client_id,
                "filename": filename,
                "file_size": file_size
            }

            response = requests.post(
                f"{self.base_url}/api/v1/video/stop",
                json=payload,
                headers=self.headers,
                timeout=5
            )

            if response.status_code == 200:
                return {"success": True, "data": response.json()}
            else:
                return {"success": False, "error": f"Status: {response.status_code}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_stats(self, client_id):
        """Получает статистику стрима"""
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/video/stats/{client_id}",
                timeout=3
            )

            if response.status_code == 200:
                return {"success": True, "data": response.json()}
            else:
                return {"success": False, "error": f"Status: {response.status_code}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_active_streams(self):
        """Получает активные стримы"""
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/video/active",
                timeout=3
            )

            if response.status_code == 200:
                return {"success": True, "data": response.json()}
            else:
                return {"success": False, "error": f"Status: {response.status_code}"}

        except Exception as e:
            return {"success": False, "error": str(e)}


class VideoRecorderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Видеорекордер - Клиент для Go сервера")
        self.root.geometry("600x500")

        # Менеджер пользователей
        self.user_manager = UserManager()
        self.current_user_id = None

        # API клиент
        self.api_client = APIClient()

        # Настройки
        self.is_recording = False
        self.is_streaming = False
        self.is_previewing = False
        self.video_writer = None
        self.cap = None
        self.recording_thread = None
        self.streaming_thread = None
        self.preview_thread = None
        self.output_file = None
        self.video_frames = []
        self.available_cameras = []
        self.selected_camera_index = 0

        # Потоковые переменные
        self.stream_id = None
        self.frame_counter = 0

        # Создаем папку для сохранения видео
        self.output_dir = "recordings"
        os.makedirs(self.output_dir, exist_ok=True)

        # Окно предпросмотра
        self.preview_window = None
        self.preview_label = None

        # Буфер для логов до создания интерфейса
        self.log_buffer = []

        # Устанавливаем backend для OpenCV
        self.set_opencv_backend()

        # Сканируем доступные камеры
        self.scan_cameras()

        # Сначала показываем окно выбора пользователя
        self.show_user_selection()

        # Если пользователь выбран, создаем основной интерфейс
        if self.current_user_id:
            self.create_main_interface()

    def show_user_selection(self):
        """Показывает окно выбора пользователя"""
        select_window = tk.Toplevel(self.root)
        select_window.title("Выбор пользователя")
        select_window.geometry("400x300")
        select_window.transient(self.root)
        select_window.grab_set()

        # Центрируем окно
        select_window.update_idletasks()
        select_window.withdraw()
        select_window.geometry("400x300")
        x = (select_window.winfo_screenwidth() // 2) - (400 // 2)
        y = (select_window.winfo_screenheight() // 2) - (300 // 2)
        select_window.geometry(f'400x300+{x}+{y}')
        select_window.deiconify()

        # Запрещаем изменение размера
        select_window.resizable(False, False)

        # Заголовок
        ttk.Label(select_window, text="Выберите пользователя",
                  font=("Arial", 14, "bold")).pack(pady=20)

        # Фрейм для выбора
        select_frame = ttk.Frame(select_window, padding="20")
        select_frame.pack()

        # Выбор пользователя
        ttk.Label(select_frame, text="Пользователь:").grid(row=0, column=0, sticky=tk.W, pady=5)

        # Получаем список пользователей
        user_list = self.user_manager.get_user_list()
        user_names = [f"{name} ({uid})" for uid, name in user_list]

        user_var = tk.StringVar()
        user_combo = ttk.Combobox(select_frame, textvariable=user_var,
                                  values=user_names, state="readonly", width=35)
        user_combo.grid(row=0, column=1, pady=5)
        user_combo.current(0)

        # Кнопки
        def on_select():
            selected_text = user_var.get()
            # Извлекаем ID пользователя из строки
            for uid, name in user_list:
                if f"{name} ({uid})" == selected_text:
                    user_info = self.user_manager.set_current_user(uid)
                    self.current_user_id = uid

                    messagebox.showinfo("Успех", f"Выбран пользователь: {user_info['name']}")
                    select_window.destroy()
                    return

        def on_cancel():
            self.root.destroy()

        button_frame = ttk.Frame(select_window)
        button_frame.pack(pady=20)

        ttk.Button(button_frame, text="Выбрать", command=on_select, width=15).grid(row=0, column=0, padx=5)
        ttk.Button(button_frame, text="Отмена", command=on_cancel, width=15).grid(row=0, column=1, padx=5)

        # Ждем закрытия окна выбора
        self.root.wait_window(select_window)

    def create_main_interface(self):
        """Создает основной интерфейс после выбора пользователя"""
        # Очищаем окно
        for widget in self.root.winfo_children():
            widget.destroy()

        # Основной фрейм
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Настройка расширения
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)

        # Заголовок с информацией о пользователе
        user = self.user_manager.get_current_user()
        header_text = f"Видеорекордер - {user['name']}"
        ttk.Label(main_frame, text=header_text,
                  font=("Arial", 14, "bold")).grid(row=0, column=0, pady=(0, 10))

        # Информация о пользователе
        user_info = f"ID пользователя: {self.current_user_id}"
        ttk.Label(main_frame, text=user_info,
                  font=("Arial", 9)).grid(row=1, column=0, pady=(0, 10))

        # Информация о сервере
        server_info = f"Сервер: {self.api_client.base_url}"
        ttk.Label(main_frame, text=server_info,
                  font=("Arial", 9)).grid(row=2, column=0, pady=(0, 10))

        # Информация о камере
        self.camera_info = tk.StringVar(value="Камера: не выбрана")
        camera_label = ttk.Label(main_frame, textvariable=self.camera_info,
                                 font=("Arial", 10))
        camera_label.grid(row=3, column=0, pady=(0, 5))

        # Кнопки управления камерой
        camera_frame = ttk.Frame(main_frame)
        camera_frame.grid(row=4, column=0, pady=(0, 10))

        ttk.Button(camera_frame, text="Выбрать камеру",
                   command=self.change_camera).grid(row=0, column=0, padx=2)

        self.preview_btn = ttk.Button(camera_frame, text="Включить предпросмотр",
                                      command=self.toggle_preview)
        self.preview_btn.grid(row=0, column=1, padx=2)

        # Панель состояния
        status_frame = ttk.LabelFrame(main_frame, text="Состояние", padding="10")
        status_frame.grid(row=5, column=0, pady=(0, 15), sticky=(tk.W, tk.E))
        status_frame.columnconfigure(1, weight=1)

        self.recording_status = tk.StringVar(value="Запись: НЕТ")
        self.streaming_status = tk.StringVar(value="Стриминг: НЕТ")
        self.stream_id_var = tk.StringVar(value="Stream ID: не установлен")

        ttk.Label(status_frame, text="Запись:", font=("Arial", 9)).grid(row=0, column=0, sticky=tk.W)
        ttk.Label(status_frame, textvariable=self.recording_status,
                  font=("Arial", 9, "bold"), foreground="red").grid(row=0, column=1, sticky=tk.W)

        ttk.Label(status_frame, text="Стриминг:", font=("Arial", 9)).grid(row=1, column=0, sticky=tk.W, pady=(5, 0))
        ttk.Label(status_frame, textvariable=self.streaming_status,
                  font=("Arial", 9, "bold"), foreground="red").grid(row=1, column=1, sticky=tk.W, pady=(5, 0))

        ttk.Label(status_frame, text="Stream ID:", font=("Arial", 9)).grid(row=2, column=0, sticky=tk.W, pady=(5, 0))
        ttk.Label(status_frame, textvariable=self.stream_id_var,
                  font=("Arial", 9), foreground="blue").grid(row=2, column=1, sticky=tk.W, pady=(5, 0))

        # Кнопки записи
        record_frame = ttk.Frame(main_frame)
        record_frame.grid(row=6, column=0, pady=(0, 10))

        # Кнопка 1
        self.btn1 = ttk.Button(record_frame, text="1. Начать запись",
                               command=self.start_recording,
                               width=20)
        self.btn1.grid(row=0, column=0, padx=2, pady=2)

        # Кнопка 2
        self.btn2 = ttk.Button(record_frame, text="2. Запись + стрим на сервер",
                               command=self.start_recording_and_stream,
                               width=20)
        self.btn2.grid(row=0, column=1, padx=2, pady=2)

        # Кнопка 3
        self.btn3 = ttk.Button(record_frame, text="3. Только стрим",
                               command=self.start_streaming_only,
                               width=20)
        self.btn3.grid(row=0, column=2, padx=2, pady=2)

        # Кнопки управления
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=7, column=0, pady=(0, 10))

        # Кнопка остановки записи
        self.stop_btn = ttk.Button(control_frame, text="Остановить запись",
                                   command=self.stop_recording,
                                   state=tk.DISABLED,
                                   width=18)
        self.stop_btn.grid(row=0, column=0, padx=2)

        # Кнопка остановки стриминга
        self.stop_stream_btn = ttk.Button(control_frame, text="Остановить стриминг",
                                          command=self.stop_streaming,
                                          state=tk.DISABLED,
                                          width=18)
        self.stop_stream_btn.grid(row=0, column=1, padx=2)

        # Кнопка получения статистики
        self.stats_btn = ttk.Button(control_frame, text="Получить статистику",
                                    command=self.get_stream_stats,
                                    width=18)
        self.stats_btn.grid(row=0, column=2, padx=2)

        # Кнопка смены пользователя
        ttk.Button(control_frame, text="Сменить пользователя",
                   command=self.change_user,
                   width=18).grid(row=1, column=0, padx=2, pady=(5, 0))

        # Кнопка теста API
        ttk.Button(control_frame, text="Тест API",
                   command=self.test_api,
                   width=18).grid(row=1, column=1, padx=2, pady=(5, 0))

        # Информация о файле
        self.file_info = tk.StringVar(value="")
        file_label = ttk.Label(main_frame, textvariable=self.file_info,
                               font=("Arial", 9), foreground="blue")
        file_label.grid(row=8, column=0, pady=(10, 0))

        # Статус соединения с сервером
        self.connection_status = tk.StringVar(value="Сервер: проверка...")
        connection_label = ttk.Label(main_frame, textvariable=self.connection_status,
                                     font=("Arial", 8), foreground="gray")
        connection_label.grid(row=9, column=0, pady=(5, 0))

        # Журнал событий
        log_frame = ttk.LabelFrame(main_frame, text="Журнал событий", padding="10")
        log_frame.grid(row=10, column=0, pady=(10, 0), sticky=(tk.W, tk.E, tk.N, tk.S))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, height=6, font=("Courier", 8), wrap=tk.WORD)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Прокрутка для журнала
        scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.log_text.configure(yscrollcommand=scrollbar.set)

        # Выводим накопленные логи из буфера
        for log_entry in self.log_buffer:
            self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)

        # Проверяем соединение с сервером
        self.check_server_connection()

        # Обновляем информацию о камере
        self.update_camera_info()

    def log_message(self, message):
        """Добавляет сообщение в журнал"""
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        log_entry = f"[{timestamp}] {message}\n"

        # Сохраняем в буфер или выводим напрямую
        if hasattr(self, 'log_text'):
            self.log_text.insert(tk.END, log_entry)
            self.log_text.see(tk.END)
        else:
            self.log_buffer.append(log_entry)

        print(log_entry.strip())

    def check_server_connection(self):
        """Проверяет соединение с Go сервером"""

        def check():
            try:
                if self.api_client.check_health():
                    endpoints = self.api_client.get_endpoints()
                    endpoint_count = len(endpoints.get('endpoints', {})) if endpoints else 0

                    self.root.after(0, lambda: self.connection_status.set(
                        f"Сервер: подключен ✓ ({endpoint_count} эндпоинтов)"
                    ))
                    self.log_message("Сервер Go доступен")
                else:
                    self.root.after(0, lambda: self.connection_status.set("Сервер: не доступен ✗"))
                    self.log_message("Сервер недоступен")
            except Exception as e:
                self.root.after(0, lambda: self.connection_status.set("Сервер: ошибка проверки"))
                self.log_message(f"Ошибка проверки сервера: {str(e)}")

        threading.Thread(target=check, daemon=True).start()

    def set_opencv_backend(self):
        """Устанавливает backend для OpenCV"""
        self.camera_backend = cv2.CAP_DSHOW
        self.log_message("Используется DirectShow backend для камер")

    def scan_cameras(self):
        """Сканирует доступные камеры"""
        self.available_cameras = []
        max_cameras_to_check = 5

        print("Сканирование доступных камер...")

        for i in range(max_cameras_to_check):
            try:
                cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap = cv2.VideoCapture(i, cv2.CAP_MSMF)
                if not cap.isOpened():
                    cap = cv2.VideoCapture(i)

                if cap.isOpened():
                    for _ in range(5):
                        ret, frame = cap.read()
                        if ret and frame is not None:
                            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                            fps = cap.get(cv2.CAP_PROP_FPS)

                            camera_name = f"Камера {i} ({width}x{height}, {fps:.1f} FPS)"
                            self.available_cameras.append({
                                'index': i,
                                'name': camera_name,
                                'backend': 'DSHOW' if 'DSHOW' in str(cap.getBackendName()) else 'MSMF' if 'MSMF' in str(
                                    cap.getBackendName()) else 'OTHER'
                            })
                            print(f"  Найдена: {camera_name}")
                            break
                    cap.release()
            except Exception as e:
                print(f"  Ошибка при проверке камеры {i}: {e}")

        if not self.available_cameras:
            print("Камеры не найдены, добавляем виртуальную камеру для теста")
            self.available_cameras = [{
                'index': 0,
                'name': "Камера 0 (виртуальная)",
                'backend': 'DSHOW'
            }]

        print(f"Найдено камер: {len(self.available_cameras)}")

    def init_camera(self):
        """Инициализация выбранной камеры"""
        if not self.available_cameras:
            messagebox.showerror("Ошибка", "Камеры не найдены!")
            return False

        try:
            camera_info = self.available_cameras[self.selected_camera_index]
            camera_index = camera_info['index']

            self.log_message(f"Инициализация камеры {camera_index} ({camera_info['name']})...")

            if camera_info['backend'] == 'DSHOW':
                self.cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
            elif camera_info['backend'] == 'MSMF':
                self.cap = cv2.VideoCapture(camera_index, cv2.CAP_MSMF)
            else:
                self.cap = cv2.VideoCapture(camera_index)

            if not self.cap.isOpened():
                self.log_message("Первая попытка не удалась, пробуем другой backend...")
                self.cap = cv2.VideoCapture(camera_index)

            if not self.cap.isOpened():
                messagebox.showerror("Ошибка",
                                     f"Не удалось открыть камеру {camera_index}\n"
                                     f"Проверьте, что камера подключена и не используется другим приложением.")
                return False

            # Устанавливаем параметры
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.cap.set(cv2.CAP_PROP_FPS, 30)

            # Проверяем, что камера работает
            for _ in range(10):
                ret, frame = self.cap.read()
                if ret and frame is not None:
                    self.log_message("Камера успешно инициализирована")
                    return True
                time.sleep(0.1)

            self.log_message("Не удалось получить кадр с камеры")
            return False

        except Exception as e:
            self.log_message(f"Ошибка инициализации камеры: {e}")
            messagebox.showerror("Ошибка", f"Ошибка камеры: {str(e)}")
            return False

    def update_camera_info(self):
        """Обновляет информацию о выбранной камере"""
        if self.available_cameras:
            camera_name = self.available_cameras[self.selected_camera_index]['name']
            self.camera_info.set(f"Камера: {camera_name}")

    def change_camera(self):
        """Смена камеры"""
        if self.is_recording:
            messagebox.showwarning("Внимание", "Сначала остановите запись!")
            return

        if self.is_previewing:
            self.stop_preview()

        if len(self.available_cameras) == 1:
            messagebox.showinfo("Информация", "Найдена только одна камера")
            return

        # Создаем диалог выбора камеры
        dialog = tk.Toplevel(self.root)
        dialog.title("Выбор камеры")
        dialog.geometry("400x200")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="Выберите камеру для записи:",
                  font=("Arial", 11)).pack(pady=20)

        # Создаем список камер
        camera_names = [cam['name'] for cam in self.available_cameras]
        camera_var = tk.StringVar(value=camera_names[self.selected_camera_index])

        camera_combo = ttk.Combobox(dialog, textvariable=camera_var,
                                    values=camera_names, state="readonly")
        camera_combo.pack(pady=10, padx=20, fill=tk.X)

        def on_ok():
            selected_index = camera_names.index(camera_var.get())
            self.selected_camera_index = selected_index

            # Освобождаем старую камеру
            if self.cap:
                self.cap.release()
                self.cap = None

            # Инициализируем новую камеру
            if self.init_camera():
                self.update_camera_info()
                dialog.destroy()

                # Если был включен предпросмотр, перезапускаем его
                if self.is_previewing:
                    time.sleep(0.5)
                    self.start_preview()
            else:
                messagebox.showerror("Ошибка", "Не удалось инициализировать камеру")

        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)

        ttk.Button(button_frame, text="OK", command=on_ok).grid(row=0, column=0, padx=5)
        ttk.Button(button_frame, text="Отмена", command=dialog.destroy).grid(row=0, column=1, padx=5)

        # Ждем закрытия диалога
        self.root.wait_window(dialog)

    def toggle_preview(self):
        """Включение/выключение предпросмотра"""
        if not self.is_previewing:
            self.start_preview()
        else:
            self.stop_preview()

    def start_preview(self):
        """Запускает окно предпросмотра"""
        if not self.cap or not self.cap.isOpened():
            if not self.init_camera():
                messagebox.showerror("Ошибка", "Не удалось инициализировать камеру!")
                return

        self.is_previewing = True
        self.preview_btn.config(text="Выключить предпросмотр")

        # Создаем окно предпросмотра
        self.preview_window = tk.Toplevel(self.root)
        self.preview_window.title(f"Предпросмотр - {self.available_cameras[self.selected_camera_index]['name']}")
        self.preview_window.geometry("640x520")
        self.preview_window.protocol("WM_DELETE_WINDOW", self.stop_preview)

        # Заголовок
        title_frame = ttk.Frame(self.preview_window)
        title_frame.pack(pady=10)

        user = self.user_manager.get_current_user()
        ttk.Label(title_frame, text=f"ПРЕДПРОСМОТР - {user['name']}",
                  font=("Arial", 12, "bold")).pack()

        # Область для изображения
        self.preview_label = ttk.Label(self.preview_window)
        self.preview_label.pack(pady=10)

        # Информационная панель
        info_frame = ttk.Frame(self.preview_window)
        info_frame.pack(pady=10)

        ttk.Label(info_frame,
                  text=f"ID пользователя: {self.current_user_id}",
                  font=("Arial", 9)).pack()

        ttk.Label(info_frame,
                  text="Закройте окно для выключения предпросмотра",
                  font=("Arial", 8), foreground="gray").pack()

        # Запускаем поток предпросмотра
        self.preview_thread = threading.Thread(target=self.update_preview, daemon=True)
        self.preview_thread.start()

        self.log_message("Предпросмотр запущен")

    def update_preview(self):
        """Обновляет изображение в окне предпросмотра"""
        preview_cap = None

        try:
            # Создаем отдельный capture для предпросмотра
            camera_index = self.available_cameras[self.selected_camera_index]['index']
            preview_cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)

            if not preview_cap.isOpened():
                preview_cap = cv2.VideoCapture(camera_index)

            if preview_cap.isOpened():
                # Устанавливаем параметры
                preview_cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                preview_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

                while self.is_previewing and preview_cap.isOpened():
                    try:
                        ret, frame = preview_cap.read()

                        if not ret or frame is None:
                            time.sleep(0.1)
                            continue

                        # Масштабируем для отображения
                        frame = cv2.resize(frame, (640, 480))

                        # Конвертируем BGR в RGB
                        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                        # Конвертируем в ImageTk
                        img = Image.fromarray(frame_rgb)
                        imgtk = ImageTk.PhotoImage(image=img)

                        # Обновляем в основном потоке
                        if self.preview_window and self.preview_label and self.preview_window.winfo_exists():
                            self.preview_window.after(0, self.update_preview_image, imgtk)

                        time.sleep(0.033)  # ~30 FPS

                    except Exception as e:
                        self.log_message(f"Ошибка в потоке предпросмотра: {e}")
                        time.sleep(0.1)

        except Exception as e:
            self.log_message(f"Ошибка запуска предпросмотра: {e}")
        finally:
            if preview_cap and preview_cap.isOpened():
                preview_cap.release()

    def update_preview_image(self, imgtk):
        """Обновляет изображение в окне предпросмотра"""
        if (self.preview_label and self.preview_window and
                self.preview_window.winfo_exists()):
            try:
                self.preview_label.imgtk = imgtk
                self.preview_label.config(image=imgtk)
            except:
                pass

    def stop_preview(self):
        """Останавливает предпросмотр"""
        self.is_previewing = False
        if self.preview_btn:
            self.preview_btn.config(text="Включить предпросмотр")

        if self.preview_thread and self.preview_thread.is_alive():
            self.preview_thread.join(timeout=1)

        if self.preview_window:
            try:
                self.preview_window.destroy()
            except:
                pass
            self.preview_window = None

        self.log_message("Предпросмотр остановлен")

    def start_recording(self):
        """Кнопка 1: Начать запись"""
        if self.is_recording:
            messagebox.showinfo("Информация", "Запись уже идет!")
            return

        if not self.cap or not self.cap.isOpened():
            if not self.init_camera():
                return

        self.start_recording_process()
        messagebox.showinfo("Успех", "Запись начата!")

    def start_recording_and_stream(self):
        """Кнопка 2: Начать запись + стрим на сервис"""
        if not self.is_recording:
            if not self.cap or not self.cap.isOpened():
                if not self.init_camera():
                    return

            self.start_recording_process()
            time.sleep(1)

        # Начинаем стриминг
        if not self.is_streaming:
            self.start_streaming()

            user = self.user_manager.get_current_user()
            messagebox.showinfo("Успех",
                                f"Запись и стриминг начаты!\n"
                                f"Пользователь: {user['name']}\n"
                                f"Stream ID: {self.stream_id}")
        else:
            messagebox.showinfo("Информация", "Стриминг уже идет на сервер!")

    def start_streaming_only(self):
        """Кнопка 3: Начать только стриминг без локальной записи"""
        if self.is_streaming:
            messagebox.showinfo("Информация", "Стриминг уже идет!")
            return

        if not self.cap or not self.cap.isOpened():
            if not self.init_camera():
                return

        # Начинаем стриминг
        self.start_streaming()

        user = self.user_manager.get_current_user()
        messagebox.showinfo("Успех",
                            f"Стриминг начат!\n"
                            f"Пользователь: {user['name']}\n"
                            f"Stream ID: {self.stream_id}")

    def start_recording_process(self):
        """Общий процесс начала записи"""
        try:
            # Генерируем имя файла с ID пользователя
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            camera_name = self.available_cameras[self.selected_camera_index]['name'].replace(" ", "_")

            # Включаем ID пользователя в имя файла
            self.output_file = os.path.join(
                self.output_dir,
                f"video_{self.current_user_id}_{camera_name}_{timestamp}.avi"
            )

            # Получаем параметры видео
            frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            if frame_width <= 0 or frame_height <= 0:
                frame_width, frame_height = 640, 480

            fps = 20.0

            # Создаем VideoWriter
            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            self.video_writer = cv2.VideoWriter(self.output_file, fourcc, fps,
                                                (frame_width, frame_height))

            # Запускаем запись в отдельном потоке
            self.is_recording = True
            self.recording_thread = threading.Thread(target=self.record_video, daemon=True)
            self.recording_thread.start()

            # Обновляем UI
            self.recording_status.set("Запись: ДА ✓")
            self.recording_status.set("Запись: ДА ✓")
            self.file_info.set(f"Файл: {os.path.basename(self.output_file)}")

            # Активируем кнопки остановки
            self.stop_btn.config(state=tk.NORMAL)
            self.btn1.config(state=tk.DISABLED)
            self.btn2.config(state=tk.DISABLED)
            self.btn3.config(state=tk.DISABLED)

            self.log_message(f"Начата запись в файл: {os.path.basename(self.output_file)}")

        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось начать запись: {str(e)}")
            self.log_message(f"Ошибка начала записи: {e}")

    def record_video(self):
        """Записывает видео"""
        error_count = 0

        while self.is_recording:
            try:
                if self.cap and self.cap.isOpened():
                    ret, frame = self.cap.read()

                    if ret and frame is not None and self.video_writer:
                        # Сохраняем кадр в файл
                        self.video_writer.write(frame)

                        # Сохраняем кадр для стриминга
                        if self.is_streaming:
                            try:
                                _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                                frame_data = base64.b64encode(buffer).decode('utf-8')

                                # Отправляем кадр на сервер
                                self.send_frame_to_server(frame_data, frame.shape[1], frame.shape[0])

                            except Exception as e:
                                self.log_message(f"Ошибка кодирования кадра: {e}")

                        error_count = 0
                    else:
                        error_count += 1
                        if error_count > 30:
                            self.log_message("Слишком много ошибок чтения кадра")
                            self.stop_recording()
                            self.root.after(0, lambda: messagebox.showerror(
                                "Ошибка", "Не удается получить изображение с камеры. Запись остановлена."))
                            break

                time.sleep(0.05)  # ~20 FPS

            except Exception as e:
                self.log_message(f"Ошибка в потоке записи: {e}")
                error_count += 1
                time.sleep(0.1)

    def start_streaming(self):
        """Начинает стриминг видео на Go сервер"""
        # Сначала запускаем стрим на сервере
        self.log_message("Запуск стрима на сервере...")

        camera_name = self.available_cameras[self.selected_camera_index]['name']
        result = self.api_client.start_stream(
            self.current_user_id,
            self.current_user_id,
            camera_name
        )

        if not result["success"]:
            messagebox.showerror("Ошибка", f"Не удалось запустить стрим: {result['error']}")
            self.log_message(f"Ошибка запуска стрима: {result['error']}")
            return

        self.stream_id = result["stream_id"]
        self.log_message(f"Стрим запущен. Stream ID: {self.stream_id}")
        self.stream_id_var.set(f"Stream ID: {self.stream_id}")

        # Запускаем стриминг
        self.is_streaming = True
        self.streaming_thread = threading.Thread(target=self.stream_to_service, daemon=True)
        self.streaming_thread.start()

        self.streaming_status.set("Стриминг: ДА ✓")
        self.stop_stream_btn.config(state=tk.NORMAL)

        self.log_message("Стриминг начат")

    def send_frame_to_server(self, frame_data, width, height):
        """Отправляет кадр на сервер"""
        if not self.is_streaming or not self.stream_id:
            return

        self.frame_counter += 1

        # Отправляем каждый 5-й кадр (для экономии трафика)
        if self.frame_counter % 5 != 0:
            return

        try:
            result = self.api_client.send_frame(
                self.stream_id,
                self.current_user_id,
                frame_data,
                width,
                height
            )

            if result["success"]:
                if self.frame_counter % 50 == 0:  # Логируем каждые 50 кадров
                    self.log_message(f"Кадр {self.frame_counter} отправлен успешно")
            else:
                if self.frame_counter % 10 == 0:  # Логируем ошибки каждые 10 кадров
                    self.log_message(f"Ошибка отправки кадра: {result['error']}")

        except Exception as e:
            if self.frame_counter % 10 == 0:
                self.log_message(f"Исключение при отправке кадра: {e}")

    def stream_to_service(self):
        """Поток для стриминга на Go сервер"""
        # Эта функция теперь не нужна, так как отправка кадров
        # происходит в record_video() через send_frame_to_server()
        # Оставляем её для совместимости
        while self.is_streaming:
            time.sleep(0.1)

    def stop_streaming(self):
        """Останавливает стриминг"""
        if not self.is_streaming:
            return

        # Останавливаем поток стриминга
        self.is_streaming = False

        if self.streaming_thread and self.streaming_thread.is_alive():
            self.streaming_thread.join(timeout=1)

        # Останавливаем стрим на сервере
        if self.stream_id:
            self.log_message("Остановка стрима на сервере...")
            result = self.api_client.stop_stream(
                self.stream_id,
                self.current_user_id,
                f"recording_{int(time.time())}.mp4"
            )

            if result["success"]:
                self.log_message("Стрим успешно остановлен на сервере")
            else:
                self.log_message(f"Ошибка остановки стрима на сервере: {result['error']}")

            self.stream_id = None
            self.stream_id_var.set("Stream ID: не установлен")

        self.streaming_status.set("Стриминг: НЕТ ✗")
        self.stop_stream_btn.config(state=tk.DISABLED)

        self.log_message("Стриминг остановлен")
        messagebox.showinfo("Информация", "Стриминг остановлен")

    def stop_recording(self):
        """Останавливает запись"""
        if not self.is_recording:
            return

        self.is_recording = False

        # Останавливаем стриминг если он идет
        if self.is_streaming:
            self.stop_streaming()

        # Ждем завершения потока записи
        if self.recording_thread and self.recording_thread.is_alive():
            self.recording_thread.join(timeout=2)

        # Освобождаем ресурсы
        if self.video_writer:
            self.video_writer.release()
            self.video_writer = None

        # Обновляем UI
        self.recording_status.set("Запись: НЕТ ✗")
        self.file_info.set(f"Запись сохранена: {os.path.basename(self.output_file)}")
        self.stop_btn.config(state=tk.DISABLED)
        self.btn1.config(state=tk.NORMAL)
        self.btn2.config(state=tk.NORMAL)
        self.btn3.config(state=tk.NORMAL)

        # Сбрасываем счетчик кадров
        self.frame_counter = 0

        self.log_message(f"Запись остановлена. Файл: {os.path.basename(self.output_file)}")
        messagebox.showinfo("Успех", f"Запись остановлена\nФайл сохранен: {self.output_file}")

    def get_stream_stats(self):
        """Получает статистику стрима"""
        if not self.current_user_id:
            messagebox.showwarning("Внимание", "Сначала выберите пользователя!")
            return

        self.log_message("Запрос статистики стрима...")

        result = self.api_client.get_stats(self.current_user_id)

        if result["success"]:
            stats = result["data"]

            # Показываем статистику в отдельном окне
            stats_window = tk.Toplevel(self.root)
            stats_window.title("Статистика стрима")
            stats_window.geometry("400x500")

            text_widget = tk.Text(stats_window, wrap=tk.WORD, font=("Courier", 9))
            text_widget.pack(expand=True, fill=tk.BOTH, padx=10, pady=10)

            # Форматируем JSON для отображения
            try:
                formatted_stats = json.dumps(stats, indent=2, ensure_ascii=False)
                text_widget.insert(tk.END, formatted_stats)
            except:
                text_widget.insert(tk.END, str(stats))

            text_widget.config(state=tk.DISABLED)

            self.log_message("Статистика получена успешно")
        else:
            messagebox.showerror("Ошибка", f"Не удалось получить статистику: {result['error']}")
            self.log_message(f"Ошибка получения статистики: {result['error']}")

    def test_api(self):
        """Тестирует API сервера"""
        self.log_message("Тестирование API сервера...")

        endpoints_result = self.api_client.get_endpoints()

        if endpoints_result:
            messagebox.showinfo(
                "Тест API",
                f"API доступен!\n"
                f"Эндпоинтов: {len(endpoints_result.get('endpoints', {}))}\n"
                f"Проверьте журнал для деталей."
            )

            # Показываем доступные эндпоинты в журнале
            self.log_message("Доступные эндпоинты:")
            for endpoint, description in endpoints_result.get('endpoints', {}).items():
                self.log_message(f"  {endpoint}: {description}")
        else:
            messagebox.showerror("Ошибка API", "Не удалось получить список эндпоинтов")

    def change_user(self):
        """Смена пользователя"""
        if self.is_recording:
            if not messagebox.askyesno("Подтверждение",
                                       "Идет запись. Вы уверены, что хотите сменить пользователя?"):
                return
            self.stop_recording()

        self.stop_preview()

        # Сбрасываем текущего пользователя
        self.current_user_id = None
        self.stream_id = None

        # Показываем окно выбора пользователя заново
        self.show_user_selection()

        # Пересоздаем интерфейс если выбрали пользователя
        if self.current_user_id:
            self.create_main_interface()

    def on_closing(self):
        """Обработчик закрытия окна"""
        if self.is_recording:
            if not messagebox.askyesno("Подтверждение",
                                       "Идет запись. Вы уверены, что хотите выйти?"):
                return

        self.stop_recording()
        self.stop_preview()

        if self.cap and self.cap.isOpened():
            self.cap.release()

        cv2.destroyAllWindows()
        print("Приложение закрыто")
        self.root.destroy()


def main():
    root = tk.Tk()
    app = VideoRecorderApp(root)

    # Обработка закрытия
    root.protocol("WM_DELETE_WINDOW", app.on_closing)

    root.mainloop()


if __name__ == "__main__":
    print("=" * 60)
    print("Видеорекордер - Клиент для Go сервера (api-gateway)")
    print("=" * 60)
    print("Проверка зависимостей...")

    try:
        import cv2

        print(f"✓ OpenCV версия: {cv2.__version__}")
    except ImportError:
        print("✗ ОШИБКА: Не установлен OpenCV!")
        print("  Установите: pip install opencv-python")
        exit(1)

    try:
        import requests

        print("✓ requests установлен")
    except ImportError:
        print("✗ ОШИБКА: Не установлен requests!")
        print("  Установите: pip install requests")
        exit(1)

    try:
        from PIL import Image

        print("✓ Pillow установлен")
    except ImportError:
        print("✗ ОШИБКА: Не установлен Pillow!")
        print("  Установите: pip install pillow")
        exit(1)

    print("\nИнструкция:")
    print("1. Сначала запустите Go сервер: make run")
    print("2. Затем запустите этот клиент")
    print("3. Сервер должен быть доступен по адресу: http://localhost:8080")
    print("4. Выберите пользователя и камеру")
    print("5. Нажмите '2. Запись + стрим на сервер' для отправки видео на сервер")
    print("6. Нажмите '3. Только стрим' для стриминга без локальной записи")
    print("7. Используйте 'Получить статистику' для просмотра статистики")
    print("\nЗапуск приложения...")
    print("=" * 60)

    main()