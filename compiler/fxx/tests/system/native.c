/* Pin/retire races and cancellation under sanitizers. No untrusted callbacks. */
#include "../../src/system/runtime.h"
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
static int64_t take(fpp_result r) {assert(r.code==FPP_OK);return r.value;}
static int64_t concurrent_read(fpp_work w) {
    int64_t ok=0;
    assert(fpp_trace_address()!=NULL);
    take(fpp_atomic_add(w.context,1));
    for(int i=0;i<2000;i++){
        fpp_result x=fpp_memory_get(w.inbox,i%257);
        if(x.code==FPP_INVALID)break;
        assert(x.code==0 && (x.value==0||x.value==42));
        x=fpp_memory_set(w.inbox,i%257,42);
        if(x.code==FPP_INVALID)break;
        assert(x.code==0);
        ok++;
    }
    return ok;
}
static int64_t send_blocked(fpp_work w) {
    take(fpp_atomic_add(w.context,1));
    return fpp_channel_send(w.inbox,w.index,-1).code;
}
static int64_t sum_jobs(fpp_work w) {
    int64_t done=0;
    for(;;) {
        fpp_result r=fpp_channel_receive(w.inbox,-1);
        if(r.code==FPP_CLOSED)break;
        assert(r.code==0);
        take(fpp_atomic_add(w.context,r.value));
        done++;
    }
    return done;
}
static int64_t joiner(fpp_work w){
    fpp_result v=fpp_task_join(w.inbox,5000);
    if(v.code==FPP_INVALID||v.code==FPP_BUSY)return -1;
    assert(!v.code);
    return v.value;
}
static int64_t constant_job(fpp_work w){return w.index;}
static void start_all(int64_t *ids,int n,fpp_worker f,int64_t input,int64_t counter) {
    for(int i=0;i<n;i++)ids[i]=take(fpp_task_create(f,(fpp_work){input,0,counter,i}));
}
static void ready(int64_t count,int n) {
    int tries=5000;
    while(take(fpp_atomic_add(count,0))!=n) {
        assert(--tries>0);
        take(fpp_pause_ms(1));
    }
}
int main(int argc,char **argv) {
    const int rounds=argc==2?atoi(argv[1]):10;
    assert(rounds>0);
    enum {workers=8};
    int64_t ids[workers];
    for(int round=0;round<rounds;round++) {
        int64_t counter=take(fpp_atomic_create(0));
        int64_t memory=take(fpp_memory_new(257,64,1));
        start_all(ids,workers,concurrent_read,memory,counter);
        ready(counter,workers);
        take(fpp_memory_drop(memory));
        int64_t other=take(fpp_memory_new(257,64,1));
        assert(memory!=other);
        assert(fpp_memory_drop(memory).code==FPP_INVALID);
        assert(fpp_channel_drop(other).code==FPP_INVALID);
        for(int i=0;i<workers;i++)take(fpp_task_join(ids[i],5000));
        for(int i=0;i<257;i++)assert(take(fpp_memory_get(other,i))==0);
        assert(fpp_real_get(other,250).code==FPP_RANGE);
        assert(fpp_memory_get(other,INT64_MAX).code==FPP_RANGE);
        take(fpp_memory_drop(other));
        assert(take(fpp_atomic_swap(counter,workers,0))==1);

        int64_t q=take(fpp_channel_create(1));
        take(fpp_channel_send(q,37,0));
        start_all(ids,workers,send_blocked,q,counter);
        ready(counter,workers);
        for(int i=0;i<workers/2;i++)take(fpp_task_cancel(ids[i]));
        for(int i=0;i<workers/2;i++)assert(take(fpp_task_join(ids[i],5000))==FPP_CANCELLED);
        take(fpp_channel_close(q));
        for(int i=workers/2;i<workers;i++)assert(take(fpp_task_join(ids[i],5000))==FPP_CLOSED);
        assert(take(fpp_channel_receive(q,0))==37);
        take(fpp_channel_drop(q));
        assert(take(fpp_atomic_swap(counter,workers,0))==1);
        q=take(fpp_channel_create(17));
        start_all(ids,workers,sum_jobs,q,counter);
        for(int i=1;i<=4000;i++)take(fpp_channel_send(q,i,5000));
        take(fpp_channel_close(q));
        int64_t jobs=0;
        for(int i=0;i<workers;i++)jobs+=take(fpp_task_join(ids[i],5000));
        assert(jobs==4000 && take(fpp_atomic_add(counter,0))==8002000);
        take(fpp_channel_drop(q));
        take(fpp_atomic_drop(counter));
        int64_t shared=take(fpp_task_create(constant_job,(fpp_work){0,0,0,1234}));
        start_all(ids,workers,joiner,shared,0);
        int joined=0;
        for(int i=0;i<workers;i++)if(take(fpp_task_join(ids[i],5000))==1234)joined++;
        assert(joined==1);
        take(fpp_pool_clear());
        assert(fpp_counter(0)==0 && fpp_counter(2)==0 && fpp_counter(4)==0);
    }
    printf("PASS %d rounds, %lld joined tasks, 0 handles, 0 live or retained buffer bytes\n",
           rounds,33LL*rounds);
    return 0;
}
