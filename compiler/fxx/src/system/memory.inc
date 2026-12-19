/* Bounded, zero-initialized storage. A checked-out buffer cannot be recycled
   until all operations that pinned it before close have completed. */
#ifdef _WIN32
#include <malloc.h>
static int reserve_aligned(void **p,size_t alignment,size_t bytes) {
    *p=_aligned_malloc(bytes,alignment);
    return *p?0:ENOMEM;
}
static void release_aligned(void *p) { if(p)_aligned_free(p); }
#else
static int reserve_aligned(void **p,size_t alignment,size_t bytes) {
    return posix_memalign(p,alignment,bytes);
}
static void release_aligned(void *p) { free(p); }
#endif
typedef struct {
    resource base;
    pthread_mutex_t lock;
    void *data;
    size_t size,align;
    int pool;
} buffer;
typedef struct {void *data; size_t size,align;} spare;
enum {POOL_SLOTS=32};
static spare pool[POOL_SLOTS];
static pthread_mutex_t mem_lock=PTHREAD_MUTEX_INITIALIZER;
static int64_t quota=INT64_C(256)*1024*1024;
static int64_t live_bytes,high_bytes,held_bytes,requests,system_allocs,reuses;
static void dispose_buffer(resource *p) {
    buffer *q=(buffer*)p;
    pthread_mutex_destroy(&q->lock);
    pthread_mutex_lock(&mem_lock);
    live_bytes-=(int64_t)q->size;
    if(q->pool && q->size<=1048576) {
        for(int j=0;j<POOL_SLOTS;j++) if(!pool[j].data) {
            pool[j]=(spare){q->data,q->size,q->align};
            q->data=NULL;
            held_bytes+=(int64_t)q->size;
            break;
        }
    }
    release_aligned(q->data);
    pthread_mutex_unlock(&mem_lock);
    free(q);
}
static void clear_unlocked(void) {
    for(int j=0;j<POOL_SLOTS;j++) {
        release_aligned(pool[j].data);
        pool[j]=(spare){0};
    }
    held_bytes=0;
}
fpp_result fpp_pool_clear(void) {
    pthread_mutex_lock(&mem_lock);
    int64_t bytes=held_bytes;
    clear_unlocked();
    pthread_mutex_unlock(&mem_lock);
    return ok(bytes);
}
fpp_result fpp_memory_limit(int64_t bytes) {
    if(bytes<0 || (uint64_t)bytes>SIZE_MAX) return err(FPP_RANGE);
    pthread_mutex_lock(&mem_lock);
    if(bytes<live_bytes) {
        pthread_mutex_unlock(&mem_lock);
        return err(FPP_BUSY);
    }
    int64_t old=quota;
    if(bytes<live_bytes+held_bytes)clear_unlocked();
    quota=bytes;
    pthread_mutex_unlock(&mem_lock);
    return ok(old);
}
fpp_result fpp_memory_new(int64_t bytes,int64_t alignment,int32_t reuse) {
    if(bytes<1 || (uint64_t)bytes>SIZE_MAX || alignment<(int64_t)sizeof(void*) ||
       alignment>1048576 || (alignment&(alignment-1)) || (reuse!=0&&reuse!=1))
        return err(FPP_RANGE);
    buffer *q=calloc(1,sizeof *q);
    if(!q)return err(FPP_NOMEM);
    if(pthread_mutex_init(&q->lock,NULL)!=0) {free(q);return err(FPP_SYSTEM);}
    q->size=(size_t)bytes;q->align=(size_t)alignment;q->pool=reuse;
    int rc=0;
    pthread_mutex_lock(&mem_lock);
    if(bytes>quota-live_bytes)rc=FPP_LIMIT;
    else {
        if(reuse)for(int j=0;j<POOL_SLOTS;j++) {
            if(pool[j].data && pool[j].size==q->size && pool[j].align==q->align) {
                q->data=pool[j].data;
                pool[j]=(spare){0};
                held_bytes-=bytes;reuses++;
                break;
            }
        }
        if(!q->data) {
            if(bytes>quota-live_bytes-held_bytes)clear_unlocked();
            if(reserve_aligned(&q->data,q->align,q->size)!=0)rc=FPP_NOMEM;
            else system_allocs++;
        }
        if(!rc) {
            requests++;live_bytes+=bytes;
            if(live_bytes>high_bytes)high_bytes=live_bytes;
        }
    }
    pthread_mutex_unlock(&mem_lock);
    if(rc) {pthread_mutex_destroy(&q->lock);free(q);return err(rc);}
    memset(q->data,0,q->size);
    return publish(&q->base,MEMORY,dispose_buffer);
}
fpp_result fpp_memory_drop(int64_t id) {return retire(id,MEMORY);}
fpp_result fpp_memory_info(int64_t id,int32_t what) {
    buffer *q=(buffer*)pin(id,MEMORY);
    if(!q)return err(FPP_INVALID);
    fpp_result r;
    switch(what) {
    case 0:r=ok((int64_t)q->size);break;
    case 1:r=ok((int64_t)q->align);break;
    case 2:r=ok((uintptr_t)q->data%q->align==0);break;
    default:r=err(FPP_RANGE);
    }
    unpin(&q->base);
    return r;
}
static int access_buffer(int64_t id,int64_t offset,void *item,size_t bytes,bool writing) {
    buffer *q=(buffer*)pin(id,MEMORY);
    if(!q)return FPP_INVALID;
    int rc=0;
    if(offset<0 || bytes>q->size || (uint64_t)offset>q->size-bytes)rc=FPP_RANGE;
    else {
        pthread_mutex_lock(&q->lock);
        char *at=(char*)q->data+offset;
        if(writing)memcpy(at,item,bytes);else memcpy(item,at,bytes);
        pthread_mutex_unlock(&q->lock);
    }
    unpin(&q->base);
    return rc;
}
fpp_result fpp_memory_get(int64_t id,int64_t offset) {
    unsigned char byte=0;
    int rc=access_buffer(id,offset,&byte,1,false);
    return status(rc,byte);
}
fpp_result fpp_memory_set(int64_t id,int64_t offset,int64_t value) {
    if(value<0||value>255)return err(FPP_RANGE);
    unsigned char byte=(unsigned char)value;
    return status(access_buffer(id,offset,&byte,1,true),0);
}
fpp_real_result fpp_real_get(int64_t id,int64_t offset) {
    double x=0;
    int rc=access_buffer(id,offset,&x,sizeof x,false);
    return (fpp_real_result){rc,x};
}
fpp_result fpp_real_set(int64_t id,int64_t offset,double x) {
    return status(access_buffer(id,offset,&x,sizeof x,true),0);
}
int64_t fpp_counter(int32_t what) {
    if(what==0)return atomic_load(&open_handles);
    if(what==1)return atomic_load(&registry_peak);
    pthread_mutex_lock(&mem_lock);
    int64_t value=-1;
    switch(what) {
    case 2:value=live_bytes;break;
    case 3:value=high_bytes;break;
    case 4:value=held_bytes;break;
    case 5:value=requests;break;
    case 6:value=system_allocs;break;
    case 7:value=reuses;break;
    case 8:value=quota;break;
    }
    pthread_mutex_unlock(&mem_lock);
    return value;
}
