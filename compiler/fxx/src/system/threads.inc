/* All blocking operations accept milliseconds. -1 means no deadline, 0 a
   nonblocking probe. Cooperative cancellation interrupts each wait slice. */
typedef struct {
    resource base;
    pthread_t thread;
    pthread_mutex_t lock;
    pthread_cond_t changed;
    _Atomic int cancelled;
    bool done,joining;
    fpp_worker worker;
    fpp_work work;
    int64_t result;
} task;
static _Thread_local task *current_task;
int32_t fpp_cancelled(void) {
    return current_task ? atomic_load(&current_task->cancelled)!=0 : 0;
}
static int64_t ns_now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return t.tv_sec*INT64_C(1000000000)+t.tv_nsec;
}
static int64_t deadline(int64_t ms) {
    if(ms< -1 || ms>INT64_C(86400000))return -1;
    return ms<0 ? INT64_MAX : ns_now()+ms*1000000;
}
static int await_change(pthread_cond_t *cond,pthread_mutex_t *mu,int64_t until) {
    if(fpp_cancelled())return FPP_CANCELLED;
    int64_t wait=until-ns_now();
    if(wait<=0)return FPP_TIMEOUT;
    if(wait>10000000)wait=10000000;
    struct timespec when;
    clock_gettime(CLOCK_REALTIME,&when);
    when.tv_nsec+=wait;
    if(when.tv_nsec>=1000000000L){when.tv_sec++;when.tv_nsec-=1000000000L;}
    int rc=pthread_cond_timedwait(cond,mu,&when);
    return rc && rc!=ETIMEDOUT ? FPP_SYSTEM : FPP_OK;
}
fpp_result fpp_pause_ms(int64_t ms) {
    if(ms<0)return err(FPP_RANGE);
    int64_t end=deadline(ms);
    if(end<0)return err(FPP_RANGE);
    while(!fpp_cancelled()) {
        int64_t left=end-ns_now();
        if(left<=0)return ok(0);
        struct timespec wait={0,(long)(left>10000000?10000000:left)};
        if(nanosleep(&wait,NULL)!=0 && errno!=EINTR)return err(FPP_SYSTEM);
    }
    return err(FPP_CANCELLED);
}

typedef struct { resource base; _Atomic int64_t value; } counter;
static void dispose_counter(resource *p){ free(p); }
fpp_result fpp_atomic_create(int64_t initial) {
    counter *v=calloc(1,sizeof *v);
    if(!v)return err(FPP_NOMEM);
    atomic_init(&v->value,initial);
    return publish(&v->base,ATOMIC,dispose_counter);
}
fpp_result fpp_atomic_add(int64_t id,int64_t change) {
    counter *v=(counter*)pin(id,ATOMIC);
    if(!v)return err(FPP_INVALID);
    int64_t old=atomic_load(&v->value);
    for(;;){
        if((change>0 && old>INT64_MAX-change)||(change<0 && old<INT64_MIN-change)){
            unpin(&v->base);return err(FPP_OVERFLOW);
        }
        if(!change||atomic_compare_exchange_weak(&v->value,&old,old+change))break;
    }
    unpin(&v->base);
    return ok(old);
}
fpp_result fpp_atomic_swap(int64_t id,int64_t expected,int64_t desired) {
    counter *v=(counter*)pin(id,ATOMIC);
    if(!v)return err(FPP_INVALID);
    int64_t changed=atomic_compare_exchange_strong(&v->value,&expected,desired);
    unpin(&v->base);
    return ok(changed);
}
fpp_result fpp_atomic_drop(int64_t id){return retire(id,ATOMIC);}

typedef struct {
    resource base;
    pthread_mutex_t lock;
    pthread_cond_t can_write,can_read;
    size_t capacity,head,count;
    bool closed;
    int64_t items[];
} channel;
static void dispose_channel(resource *p) {
    channel *q=(channel*)p;
    pthread_cond_destroy(&q->can_read);
    pthread_cond_destroy(&q->can_write);
    pthread_mutex_destroy(&q->lock);
    free(q);
}
fpp_result fpp_channel_create(int64_t n) {
    if(n<1||n>1048576)return err(FPP_RANGE);
    channel *q=calloc(1,sizeof *q+(size_t)n*sizeof(int64_t));
    if(!q)return err(FPP_NOMEM);
    if(pthread_mutex_init(&q->lock,NULL))goto failed;
    if(pthread_cond_init(&q->can_read,NULL))goto fail_lock;
    if(pthread_cond_init(&q->can_write,NULL))goto fail_cond;
    q->capacity=(size_t)n;
    return publish(&q->base,CHANNEL,dispose_channel);
fail_cond:
    pthread_cond_destroy(&q->can_read);
fail_lock:
    pthread_mutex_destroy(&q->lock);
failed:
    free(q);
    return err(FPP_SYSTEM);
}
static fpp_result transfer_item(int64_t id,bool writing,int64_t value,int64_t ms) {
    int64_t until=deadline(ms);
    if(until<0)return err(FPP_RANGE);
    channel *q=(channel*)pin(id,CHANNEL);
    if(!q)return err(FPP_INVALID);
    pthread_mutex_lock(&q->lock);
    int code=FPP_OK;
    while(!q->closed && (writing?q->count==q->capacity:q->count==0)){
        code=await_change(writing?&q->can_write:&q->can_read,&q->lock,until);
        if(code)break;
    }
    if(!code && fpp_cancelled())code=FPP_CANCELLED;
    if(!code && q->closed && (writing||!q->count))code=FPP_CLOSED;
    if(!code) {
        if(writing) {
            q->items[(q->head+q->count)%q->capacity]=value;
            q->count++;
            pthread_cond_signal(&q->can_read);
            value=0;
        }else{
            value=q->items[q->head];
            q->head=(q->head+1)%q->capacity;
            q->count--;
            pthread_cond_signal(&q->can_write);
        }
    }
    pthread_mutex_unlock(&q->lock);
    unpin(&q->base);
    return status(code,code?0:value);
}
fpp_result fpp_channel_send(int64_t id,int64_t x,int64_t ms){return transfer_item(id,true,x,ms);}
fpp_result fpp_channel_receive(int64_t id,int64_t ms){return transfer_item(id,false,0,ms);}
fpp_result fpp_channel_count(int64_t id) {
    channel *q=(channel*)pin(id,CHANNEL);
    if(!q)return err(FPP_INVALID);
    pthread_mutex_lock(&q->lock);
    int64_t count=(int64_t)q->count;
    pthread_mutex_unlock(&q->lock);
    unpin(&q->base);
    return ok(count);
}
fpp_result fpp_channel_close(int64_t id) {
    channel *q=(channel*)pin(id,CHANNEL);
    if(!q)return err(FPP_INVALID);
    pthread_mutex_lock(&q->lock);
    q->closed=true;
    pthread_cond_broadcast(&q->can_read);
    pthread_cond_broadcast(&q->can_write);
    pthread_mutex_unlock(&q->lock);
    unpin(&q->base);
    return ok(0);
}
fpp_result fpp_channel_drop(int64_t id) {
    fpp_result r=fpp_channel_close(id);
    return r.code?r:retire(id,CHANNEL);
}

typedef struct {
    resource base;
    pthread_mutex_t lock;
    pthread_cond_t available;
    pthread_t owner;
    bool held,closing;
} mutex_handle;
static void dispose_mutex(resource *p){
    mutex_handle *m=(mutex_handle*)p;
    pthread_mutex_destroy(&m->lock);
    pthread_cond_destroy(&m->available);
    free(m);
}
fpp_result fpp_mutex_create(void) {
    mutex_handle *m=calloc(1,sizeof *m);
    if(!m)return err(FPP_NOMEM);
    if(pthread_mutex_init(&m->lock,NULL)){free(m);return err(FPP_SYSTEM);}
    if(pthread_cond_init(&m->available,NULL)){
        pthread_mutex_destroy(&m->lock);free(m);return err(FPP_SYSTEM);
    }
    return publish(&m->base,MUTEX,dispose_mutex);
}
fpp_result fpp_mutex_lock(int64_t id,int64_t ms) {
    int64_t until=deadline(ms);
    if(until<0)return err(FPP_RANGE);
    mutex_handle *m=(mutex_handle*)pin(id,MUTEX);
    if(!m)return err(FPP_INVALID);
    int rc=0;
    pthread_mutex_lock(&m->lock);
    while(m->held && !m->closing){
        if(pthread_equal(m->owner,pthread_self())) {rc=FPP_BUSY;break;}
        rc=await_change(&m->available,&m->lock,until);
        if(rc)break;
    }
    if(!rc && fpp_cancelled())rc=FPP_CANCELLED;
    if(!rc && m->closing)rc=FPP_CLOSED;
    if(!rc){m->held=true;m->owner=pthread_self();}
    pthread_mutex_unlock(&m->lock);
    unpin(&m->base);
    return status(rc,0);
}
fpp_result fpp_mutex_unlock(int64_t id) {
    mutex_handle *m=(mutex_handle*)pin(id,MUTEX);
    if(!m)return err(FPP_INVALID);
    pthread_mutex_lock(&m->lock);
    int rc=0;
    if(!m->held||!pthread_equal(m->owner,pthread_self()))rc=FPP_OWNER;
    else {
        m->held=false;
        pthread_cond_signal(&m->available);
    }
    pthread_mutex_unlock(&m->lock);
    unpin(&m->base);
    return status(rc,0);
}
fpp_result fpp_mutex_drop(int64_t id) {
    mutex_handle *m=(mutex_handle*)pin(id,MUTEX);
    if(!m)return err(FPP_INVALID);
    pthread_mutex_lock(&m->lock);
    int rc=FPP_BUSY;
    if(!m->held&&!m->closing){
        m->closing=true;
        pthread_cond_broadcast(&m->available);
        rc=retire(id,MUTEX).code;
    }
    pthread_mutex_unlock(&m->lock);
    unpin(&m->base);
    return status(rc,0);
}

static void dispose_task(resource *p) {
    task *t=(task*)p;
    pthread_cond_destroy(&t->changed);
    pthread_mutex_destroy(&t->lock);
    free(t);
}
static void *worker_entry(void *argument) {
    task *t=argument;
    current_task=t;
    int64_t answer=t->worker(t->work);
    pthread_mutex_lock(&t->lock);
    t->result=answer;
    t->done=true;
    pthread_cond_broadcast(&t->changed);
    pthread_mutex_unlock(&t->lock);
    current_task=NULL;
    return NULL;
}
fpp_result fpp_task_create(fpp_worker worker,fpp_work work) {
    if(!worker)return err(FPP_INVALID);
    task *t=calloc(1,sizeof *t);
    if(!t)return err(FPP_NOMEM);
    if(pthread_mutex_init(&t->lock,NULL)){free(t);return err(FPP_SYSTEM);}
    if(pthread_cond_init(&t->changed,NULL)){
        pthread_mutex_destroy(&t->lock);free(t);return err(FPP_SYSTEM);
    }
    t->worker=worker;t->work=work;
    atomic_init(&t->cancelled,0);
    fpp_result result=publish(&t->base,TASK,dispose_task);
    if(result.code)return result;
    pthread_mutex_lock(&t->lock);
    int rc=pthread_create(&t->thread,NULL,worker_entry,t);
    if(rc){t->joining=true;pthread_cond_broadcast(&t->changed);}
    pthread_mutex_unlock(&t->lock);
    if(rc){retire(result.value,TASK);return err(FPP_SYSTEM);}
    return result;
}
fpp_result fpp_task_join(int64_t id,int64_t ms) {
    int64_t until=deadline(ms);
    if(until<0)return err(FPP_RANGE);
    task *t=(task*)pin(id,TASK);
    if(!t)return err(FPP_INVALID);
    if(t==current_task){unpin(&t->base);return err(FPP_BUSY);}
    int rc=0;
    int64_t answer=0;
    pthread_mutex_lock(&t->lock);
    while(!t->done&&!t->joining) {
        rc=await_change(&t->changed,&t->lock,until);
        if(rc)break;
    }
    if(!rc && t->joining)rc=FPP_BUSY;
    if(!rc){
        t->joining=true;
        answer=t->result;
    }
    pthread_mutex_unlock(&t->lock);
    if(!rc) {
        if(pthread_join(t->thread,NULL)) {
            pthread_mutex_lock(&t->lock);
            t->joining=false;
            pthread_mutex_unlock(&t->lock);
            rc=FPP_SYSTEM;
        }else rc=retire(id,TASK).code;
    }
    unpin(&t->base);
    return status(rc,answer);
}
fpp_result fpp_task_cancel(int64_t id) {
    task *t=(task*)pin(id,TASK);
    if(!t)return err(FPP_INVALID);
    atomic_store(&t->cancelled,1);
    unpin(&t->base);
    return ok(0);
}
