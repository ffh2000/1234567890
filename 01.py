from multiprocessing import Process, Queue, shared_memory
import array
import time

# Функция для вычисления квадрата числа и записи результата в разделяемую память
def compute_square(shm_name, index, queue, n):
    # Подключаемся к разделяемой памяти
    shm = shared_memory.SharedMemory(name=shm_name)
    shared_array = memoryview(shm.buf).cast('i')[:n]
    # Создаём массив на основе разделяемой памяти
    # shared_array = array.array('i', shm.buf)  # 'i' означает int
    print(f"shared_array: {shared_array.tolist()}")

    # Вычисляем квадрат числа по индексу
    num = shared_array[index]
    result = num ** 2
    shared_array[index] = result

    # Отправляем результат в очередь для дополнительной проверки
    queue.put((index, result))

    # Закрываем доступ к разделяемой памяти
    shared_array.release()
    shm.close()

    # Имитация задержки
    time.sleep(1)

if __name__ == "__main__":
    # Создаём очередь для обмена результатами
    queue = Queue()
    data = array.array('i', [1, 2, 3])  # Массив целых чисел
    n = len(data)

    shm = shared_memory.SharedMemory(create=True, size=n * data.itemsize)
    # Копируем данные в разделяемую память
    shared_array = shm.buf.cast('i')[:n]
    shared_array[:] = data[:]
    print(f"CREATEED shared_array: {shared_array.tolist()}")
    shared_array.release()

    # Создаём и запускаем процессы
    processes = []
    for i in range(len(data)):
        process = Process(target=compute_square, args=(shm.name, i, queue, n))
        processes.append(process)
        process.start()

    # Ожидаем завершения всех процессов
    for process in processes:
        process.join()

    # Чтение результатов из очереди
    print("\nРезультаты, полученные из очереди:")
    while not queue.empty():
        index, result = queue.get()
        print(f"Индекс {index}, квадрат = {result}")

    # Чтение итогового массива из разделяемой памяти
    print("\nИтоговый массив в разделяемой памяти:")
    # shared_array = array.array('i', shm.buf)  # Обновляем ссылку на массив
    shared_array = memoryview(shm.buf).cast('i')[:len(data)]
    print(shared_array.tolist())  # Преобразуем в список для вывода
    shared_array.release()

    # Освобождаем ресурсы разделяемой памяти
    shm.close()
    shm.unlink()

    print("Все процессы завершены.")