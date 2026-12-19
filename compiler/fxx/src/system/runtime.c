/* POSIX layout, synchronization and storage primitives for the F++ standard
   library. The public typed operations live in the F++ standard library. */
#ifndef __APPLE__
#define _GNU_SOURCE
#else
#define _DARWIN_C_SOURCE
#endif
#define _POSIX_C_SOURCE 200809L
#include "runtime.h"
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {int32_t depth,frame[2049],line[2049];} fpp_stack;
static _Thread_local fpp_stack trace;
void *fpp_trace_address(void) { return &trace; }

static fpp_result status(int code,int64_t value) {
    return (fpp_result){code,value};
}
static fpp_result ok(int64_t value) {return status(FPP_OK,value);}
static fpp_result err(int code) {return status(code,0);}

enum {MEMORY=1,ATOMIC,CHANNEL,MUTEX,TASK,STREAM,FOLDER,JOB,
#ifdef _WIN32
      NETWORK_SLOT,
#else
      SOCKET,
#endif
      TLS,DB,QUERY,EVENTS,PARCEL};
typedef struct resource resource;
struct resource {
    int type;
    unsigned pins;
    void (*destroy)(resource *);
};
typedef struct {
    resource *p;
    uint64_t generation;
    unsigned next;
} slot;
enum { INDEX_BITS=20, MAX_SLOTS=(1<<INDEX_BITS)-1 };
static const uint64_t max_gen=INT64_MAX>>INDEX_BITS;
static pthread_mutex_t reg_lock=PTHREAD_MUTEX_INITIALIZER;
static slot *slots;
static unsigned slot_count, first_free;
static _Atomic int64_t open_handles, registry_peak;
static void raise_peak(_Atomic int64_t *counter,int64_t val) {
    int64_t peak=atomic_load(counter);
    while(peak<val && !atomic_compare_exchange_weak(counter,&peak,val)){}
}
static int grow_registry(void) {
    unsigned size=slot_count?2*slot_count:32;
    if (size>MAX_SLOTS) size=MAX_SLOTS;
    if (slot_count==size) return FPP_LIMIT;
    slot *p=realloc(slots,((size_t)size+1)*sizeof *p);
    if(!p)return FPP_NOMEM;
    slots=p;
    for(unsigned i=slot_count+1;i<=size;i++) {
        slots[i]=(slot){NULL,1,first_free};first_free=i;
    }
    slot_count=size;
    return FPP_OK;
}
/* Ownership enters the registry as one pin. A successful lookup holds a pin
   until the caller finishes. Retired handles cannot be looked up again. */
static fpp_result publish(resource *p,int type,void (*destroy)(resource *)) {
    pthread_mutex_lock(&reg_lock);
    int rc=first_free?FPP_OK:grow_registry();
    if(rc) {
        pthread_mutex_unlock(&reg_lock);
        destroy(p);
        return err(rc);
    }
    unsigned k=first_free;
    first_free=slots[k].next;
    slots[k].p=p;
    *p=(resource){type,1,destroy};
    uint64_t id=(slots[k].generation<<INDEX_BITS)|k;
    raise_peak(&registry_peak,atomic_fetch_add(&open_handles,1)+1);
    pthread_mutex_unlock(&reg_lock);
    return ok((int64_t)id);
}
static resource *lookup_locked(int64_t id,int type) {
    if(id<=0)return NULL;
    unsigned k=(unsigned)id&MAX_SLOTS;
    if(!k||k>slot_count)return NULL;
    slot *s=&slots[k];
    if(s->generation!=((uint64_t)id>>INDEX_BITS)||!s->p||s->p->type!=type)return NULL;
    return s->p;
}
static resource *pin(int64_t id,int type) {
    pthread_mutex_lock(&reg_lock);
    resource *p=lookup_locked(id,type);
    if(p) {
        if(p->pins==UINT_MAX)p=NULL;
        else p->pins++;
    }
    pthread_mutex_unlock(&reg_lock);
    return p;
}
static void unpin(resource *p) {
    pthread_mutex_lock(&reg_lock);
    assert(p && p->pins);
    bool final=--p->pins==0;
    pthread_mutex_unlock(&reg_lock);
    if(final)p->destroy(p);
}
static fpp_result retire(int64_t id,int type) {
    pthread_mutex_lock(&reg_lock);
    resource *p=lookup_locked(id,type);
    if(!p) {
        pthread_mutex_unlock(&reg_lock);
        return err(FPP_INVALID);
    }
    unsigned k=(unsigned)id&MAX_SLOTS;
    slots[k].p=NULL;
    if(slots[k].generation<max_gen) {
        slots[k].generation++;
        slots[k].next=first_free;
        first_free=k;
    }
    atomic_fetch_sub(&open_handles,1);
    pthread_mutex_unlock(&reg_lock);
    unpin(p);
    return ok(0);
}

#include "memory.inc"
#include "threads.inc"
#include "streams.inc"
#include "ipc.inc"
int64_t fpp_now_ns(void){
#ifdef __APPLE__
    return (int64_t)clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
#else
    return ns_now();
#endif
}

#if defined(FPP_SERVICES) || defined(FPP_LOCAL_SERVICES)
#include "services.h"
#include "security.inc"
#ifdef FPP_SERVICES
#include "network.inc"
#endif
#include "database.inc"
#endif
