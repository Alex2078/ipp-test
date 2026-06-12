#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import socket
import subprocess
import tempfile
import os
from datetime import datetime

# Для генерации PDF с нужным шрифтом
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm

# Конфигурация
IPP_PORT = 631
SOCKET_TIMEOUT = 2  # секунды
FONT_NAME = 'Verdana'
# Путь к файлу шрифта Verdana (измените при необходимости)
# В Ubuntu/Debian установите ttf-mscorefonts-installer
FONT_PATH = '/usr/share/fonts/truetype/msttcorefonts/Verdana.ttf'
# Альтернативный шрифт, если Verdana не найден
FALLBACK_FONT = 'Helvetica'

# Список IP-адресов (можно заменить на чтение из файла или аргументов)
IP_LIST = [
    '192.168.1.10',
    '192.168.1.20',
    # добавьте нужные адреса
]

def check_port(ip: str, port: int, timeout: float) -> bool:
    """Проверяет, открыт ли TCP-порт на удалённом хосте."""
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False

def get_hostname(ip: str) -> str:
    """Пытается получить имя хоста по IP; при неудаче возвращает IP."""
    try:
        hostname, _, _ = socket.gethostbyaddr(ip)
        return hostname
    except socket.herror:
        return ip

def register_font():
    """Регистрирует шрифт Verdana в reportlab, если доступен, иначе использует fallback."""
    try:
        if os.path.exists(FONT_PATH):
            pdfmetrics.registerFont(TTFont(FONT_NAME, FONT_PATH))
            return FONT_NAME
        else:
            print(f"Предупреждение: шрифт {FONT_NAME} не найден по пути {FONT_PATH}. Используется {FALLBACK_FONT}.")
            return FALLBACK_FONT
    except Exception as e:
        print(f"Ошибка загрузки шрифта: {e}. Используется {FALLBACK_FONT}.")
        return FALLBACK_FONT

def create_verification_pdf(hostname: str, ip: str, output_path: str, font: str):
    """Создаёт PDF-файл с проверочным текстом."""
    c = canvas.Canvas(output_path, pagesize=A4)
    width, height = A4

    # Основной текст (шрифт 32 pt)
    c.setFont(font, 32)
    text1 = f"Проверка печати IPP на устройстве {hostname} c ip адресом {ip} выполнена успешно."
    # Разбивка на строки, чтобы не вылезать за поля
    lines = []
    # Простой перенос: разбиваем по словам, но для демонстрации оставим как есть
    # Если строка слишком длинная, reportlab обрежет, лучше разбить вручную
    # Для простоты ограничимся тем, что зададим ширину текста
    max_width = width - 40*mm
    c.setFont(font, 32)
    # Используем метод splitLines, но он не тривиален. Вместо этого можно сделать приблизительно:
    # Примем, что текст помещается на одну строку, иначе обрежем
    # Для надёжности - рисуем вручную с переносом
    # Упрощённо: рисуем как есть, пользователь может отредактировать размер шрифта
    # Лучше использовать textObject и textLines, но для краткости:
    lines1 = []
    words = text1.split()
    current_line = []
    for word in words:
        test_line = ' '.join(current_line + [word])
        # Приблизительная оценка ширины (символы * 0.6 * размер)
        if c.stringWidth(test_line, font, 32) < max_width:
            current_line.append(word)
        else:
            lines1.append(' '.join(current_line))
            current_line = [word]
    if current_line:
        lines1.append(' '.join(current_line))
    # Рисуем строки основного текста
    y = height - 50*mm
    for line in lines1:
        c.drawString(20*mm, y, line)
        y -= 40  # межстрочный интервал

    # Пустая строка перед датой
    y -= 20

    # Дата и время (шрифт 16 pt)
    c.setFont(font, 16)
    now = datetime.now()
    date_time_str = now.strftime("%Y-%m-%d %H:%M:%S")
    text2 = f"{date_time_str}"
    c.drawString(20*mm, y, text2)

    c.save()

def print_via_ipp(ip: str, pdf_path: str) -> bool:
    """Отправляет PDF-файл на печать через IPP с использованием lp (CUPS)."""
    uri = f"ipp://{ip}:{IPP_PORT}/ipp/print"
    try:
        # Команда lp отправляет задание напрямую на URI без предварительного добавления принтера
        result = subprocess.run(
            ['lp', '-d', uri, pdf_path],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            print(f"  Печать на {ip} успешно отправлена")
            return True
        else:
            print(f"  Ошибка печати на {ip}: {result.stderr.strip()}")
            return False
    except subprocess.TimeoutExpired:
        print(f"  Тайм-аут при печати на {ip}")
        return False
    except FileNotFoundError:
        print("  Команда 'lp' не найдена. Установите CUPS (sudo apt install cups) или используйте другой метод.")
        return False

def main():
    # Регистрируем шрифт
    used_font = register_font()
    print("Начинаем проверку IPP-устройств...")
    success_count = 0
    for ip in IP_LIST:
        print(f"\nПроверка {ip}:{IPP_PORT}...")
        if not check_port(ip, IPP_PORT, SOCKET_TIMEOUT):
            print(f"  Порт {IPP_PORT} закрыт или недоступен, пропускаем.")
            continue

        print(f"  Порт {IPP_PORT} открыт, получаем имя хоста...")
        hostname = get_hostname(ip)
        print(f"  Имя устройства: {hostname}")

        # Создаём временный PDF
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_file:
            pdf_path = tmp_file.name

        try:
            print("  Генерация PDF...")
            create_verification_pdf(hostname, ip, pdf_path, used_font)

            print("  Отправка на печать через IPP...")
            if print_via_ipp(ip, pdf_path):
                success_count += 1
            else:
                print(f"  Не удалось напечатать на {ip}")
        except Exception as e:
            print(f"  Ошибка при обработке {ip}: {e}")
        finally:
            # Удаляем временный файл
            if os.path.exists(pdf_path):
                os.unlink(pdf_path)

    print(f"\nГотово. Успешно обработано устройств с печатью: {success_count} из {len(IP_LIST)}")

if __name__ == "__main__":
    main()
