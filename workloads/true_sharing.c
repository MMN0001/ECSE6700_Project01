#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>

#ifndef ITER
#define ITER 200000
#endif

static volatile uint64_t data = 0;
static volatile uint64_t flag = 0;

typedef struct {
    int role;
    int ncons;
    volatile int* barrier;
} arg_t;

static inline void barrier_wait(volatile int* b, int total) {
    __sync_fetch_and_add(b, 1);
    while (*b < total) { }
}

void* producer(void* p) {
    arg_t* a = (arg_t*)p;
    barrier_wait(a->barrier, a->ncons + 1);

    for (uint64_t i = 0; i < ITER; i++) {
        data = i;
        flag = 1;
        while (flag) { }
    }
    return 0;
}

void* consumer(void* p) {
    arg_t* a = (arg_t*)p;
    volatile uint64_t sink = 0;
    barrier_wait(a->barrier, a->ncons + 1);

    for (uint64_t i = 0; i < ITER; i++) {
        while (!flag) { }
        sink += data;
        flag = 0;
    }
    (void)sink;
    return 0;
}

int main(int argc, char** argv) {
    int n = 2;
    if (argc >= 2) n = atoi(argv[1]);
    if (n < 2) n = 2;

    int ncons = n - 1;
    if (ncons > 32) ncons = 32;

    pthread_t prod;
    pthread_t cons[32];
    arg_t prod_arg;
    arg_t cons_arg[32];
    volatile int barrier = 0;

    flag = 0;

    prod_arg.role = 0;
    prod_arg.ncons = ncons;
    prod_arg.barrier = &barrier;

    pthread_create(&prod, 0, producer, &prod_arg);

    for (int i = 0; i < ncons; i++) {
        cons_arg[i].role = 1;
        cons_arg[i].ncons = ncons;
        cons_arg[i].barrier = &barrier;
        pthread_create(&cons[i], 0, consumer, &cons_arg[i]);
    }

    pthread_join(prod, 0);
    for (int i = 0; i < ncons; i++) {
        pthread_join(cons[i], 0);
    }

    return 0;
}
