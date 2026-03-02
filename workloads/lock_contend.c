#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>

#ifndef ITER
#define ITER 200000
#endif

static volatile int lockv = 0;
static volatile uint64_t counter = 0;

static inline void lock() {
    while (__sync_lock_test_and_set(&lockv, 1)) { }
}

static inline void unlock() {
    __sync_lock_release(&lockv);
}

void* worker(void* p) {
    (void)p;
    for (uint64_t i = 0; i < ITER; i++) {
        lock();
        counter++;
        unlock();
    }
    return 0;
}

int main(int argc, char** argv) {
    int n = 2;
    if (argc >= 2) n = atoi(argv[1]);
    if (n < 1) n = 1;
    if (n > 32) n = 32;

    pthread_t th[32];

    for (int i = 0; i < n; i++) {
        pthread_create(&th[i], 0, worker, 0);
    }

    for (int i = 0; i < n; i++) {
        pthread_join(th[i], 0);
    }

    return 0;
}
