#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>

#ifndef ITER
#define ITER 200000
#endif

typedef struct {
    volatile uint64_t v[16];
} shared_t;

static shared_t shared;

typedef struct {
    int tid;
} arg_t;

void* worker(void* p) {
    arg_t* a = (arg_t*)p;
    volatile uint64_t* x = &shared.v[a->tid];
    for (uint64_t i = 0; i < ITER; i++) {
        (*x)++;
    }
    return 0;
}

int main(int argc, char** argv) {
    int n = 2;
    if (argc >= 2) n = atoi(argv[1]);
    if (n < 1) n = 1;
    if (n > 16) n = 16;

    pthread_t th[16];
    arg_t args[16];

    for (int i = 0; i < n; i++) {
        args[i].tid = i;
        pthread_create(&th[i], 0, worker, &args[i]);
    }

    for (int i = 0; i < n; i++) {
        pthread_join(th[i], 0);
    }

    return 0;
}
