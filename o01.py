from multiprocessing import Process, shared_memory, Lock
import array

def worker(shm_name, lock):
    shm = shared_memory.SharedMemory(name=shm_name)
    # counter = array.array('q', shm.buf)  # 'q' означает целые числа (int64)
    counter = memoryview(shm.buf).cast('q')

    for _ in range(5):
        with lock:
            counter[0] += 1  # Увеличиваем счётчик

    shm.close()

if __name__ == "__main__":
    shm = shared_memory.SharedMemory(create=True, size=array.array('q', [0]).itemsize)  # Создаём разделяемую память для int64
    # counter = array.array('q', shm.buf)
    counter = memoryview(shm.buf).cast('q')
    counter[0] = 0  # Инициализируем счётчик значением 0

    lock = Lock()
    processes = [Process(target=worker, args=(shm.name, lock)) for _ in range(3)]

    for p in processes:
        p.start()
    for p in processes:
        p.join()

    final_value = array.array('q', shm.buf)[0]
    print("Итоговое значение:", final_value)

    shm.close()
    shm.unlink()