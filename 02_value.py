import multiprocessing

def increment(shared_value):
    for _ in range(10):
        shared_value.value += 1

if __name__ == '__main__':
    shared_value = multiprocessing.Value('i', 0)
    process = multiprocessing.Process(target=increment, args=(shared_value,))
    process.start()
    process.join()

    print(f"Итоговое значение: {shared_value.value}")