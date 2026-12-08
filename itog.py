import ctypes
import logging
import os
import re
import sys
import time
from datetime import datetime

# ---------- Настройки ----------
TASKS_FILE = "tasks.txt"
LOG_FILE = "program.log"
CHECK_INTERVAL = 20  # секунд между проверками времени
FILE_CHECK_INTERVAL = 2  # секунд между проверками изменений файла

# ---------- Логирование ----------
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    encoding="utf-8",
)

# ---------- Перехват ESC ----------
_old_terminal_settings = None

def setup_esc_listener():
    """Готовит терминал к неблокирующему чтению клавиатуры (ESC)."""
    global _old_terminal_settings
    if os.name == "nt":
        return  # msvcrt работает без настройки
    try:
        import termios
        import tty
        _old_terminal_settings = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())
    except Exception as e:
        logging.warning(f"Не удалось настроить терминал для ESC: {e}")


def restore_terminal():
    """Возвращает терминал в исходное состояние."""
    if os.name != "nt" and _old_terminal_settings is not None:
        try:
            import termios
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, _old_terminal_settings)
        except Exception:
            pass


def esc_pressed() -> bool:
    """Возвращает True, если нажат ESC."""
    return bool(ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000)


# ---------- Звук ----------
def play_sound():
    """Подаёт звуковой сигнал (кроссплатформенно, по возможности)."""
    try:
        if os.name == "nt":
            import winsound
            winsound.Beep(1000, 700)
        else:
            print("\a", end="", flush=True)
    except Exception as e:
        logging.warning(f"Не удалось воспроизвести звук: {e}")


# ---------- Парсинг задач ----------
def parse_task(line: str):
    TIME_RE = re.compile(r"\b([0-2]?\d):([0-5]\d)\b")
    match = TIME_RE.search(line)
    if not match:
        return None

    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None

    time_str = f"{hour:02d}:{minute:02d}"
    description = (line[:match.start()] + line[match.end():]).strip()
    description = re.sub(r"^\s*в\s+", "", description, flags=re.IGNORECASE).strip()
    description = re.sub(r"\s+в\s*$", "", description, flags=re.IGNORECASE).strip()

    if not description:
        return None
    return time_str, description


def load_tasks():
    tasks = []
    if not os.path.exists(TASKS_FILE):
        logging.error(f"Файл {TASKS_FILE} не найден.")
        print(f"[Ошибка] Файл {TASKS_FILE} не найден. Создайте его и добавьте задачи.")
        return tasks

    try:
        with open(TASKS_FILE, "r", encoding="utf-8") as f:
            content = f.read().strip()
    except Exception as e:
        logging.error(f"Ошибка чтения {TASKS_FILE}: {e}")
        print(f"[Ошибка] Не удалось прочитать файл: {e}")
        return tasks

    if not content:
        logging.warning(f"Файл {TASKS_FILE} пуст.")
        return tasks

    for i, line in enumerate(content.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        parsed = parse_task(line)
        if parsed:
            tasks.append(parsed)
        else:
            logging.warning(f"Строка {i} пропущена (неверный формат): {line!r}")
    return tasks


def save_tasks(tasks):
    try:
        with open(TASKS_FILE, "w", encoding="utf-8") as f:
            for t, d in tasks:
                f.write(f"в {t} {d}\n")
        logging.info("Файл задач обновлён после удаления выполненной задачи.")
    except Exception as e:
        logging.error(f"Ошибка записи в {TASKS_FILE}: {e}")


# ---------- Утилиты ----------
def show_tasks(tasks):
    if not tasks:
        print("Список задач пуст.")
        return
    print("Загружены задачи:")
    for t, d in tasks:
        print(f"в {t} {d}")
    print("-" * 15)


def file_signature():
    try:
        st = os.stat(TASKS_FILE)
        return st.st_mtime_ns, st.st_size
    except FileNotFoundError:
        return None


def notify(task):
    time_str, desc = task
    msg = f"Напоминание: в {time_str} {desc}"
    print(msg, flush=True)
    play_sound()
    logging.info(msg)


# ---------- main ----------
def main():
    logging.info("=== Запуск программы ===")

    setup_esc_listener()
    print("Для выхода нажмите ESC.")

    try:
        tasks = load_tasks()
        show_tasks(tasks)

        last_sig = file_signature()
        last_file_check = time.time()
        last_time_check = 0.0
        notified_ids = set()

        print("Проверка задач запущена.")
        logging.info("Проверка задач запущена.")

        while True:
            # --- Выход по ESC ---
            if esc_pressed():
                print("\nНажат ESC — завершение работы.")
                logging.info("=== Завершение работы (ESC) ===")
                break

            now = datetime.now()
            current_hm = now.strftime("%H:%M")

            # --- Проверка задач по времени ---
            if time.time() - last_time_check >= CHECK_INTERVAL:
                last_time_check = time.time()

                due = [
                    t for t in tasks
                    if t[0] == current_hm and (t[0], t[1]) not in notified_ids
                ]

                if due:
                    for task in due:
                        notify(task)
                        notified_ids.add((task[0], task[1]))
                    tasks = [t for t in tasks if t not in due]
                    save_tasks(tasks)

            # --- Проверка изменений в файле ---
            if time.time() - last_file_check >= FILE_CHECK_INTERVAL:
                last_file_check = time.time()
                sig = file_signature()
                if sig != last_sig:
                    last_sig = sig
                    logging.info("Обнаружены изменения в файле задач. Перезагрузка...")
                    print("[Инфо] Файл задач был изменён, обновляем список...")
                    tasks = load_tasks()
                    show_tasks(tasks)

            time.sleep(0.2)  # короткая пауза, чтобы ESC ловился отзывчиво

    except KeyboardInterrupt:
        print("\nЗавершение работы (Ctrl+C).")
        logging.info("=== Завершение работы (Ctrl+C) ===")
    finally:
        restore_terminal()


if __name__ == "__main__":
    main()
