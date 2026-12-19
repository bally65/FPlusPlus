/* Nonblocking POSIX transport. An instance has one event-loop owner. Other
   threads may request shutdown. Each connection has bounded input and output,
   and no reads are enabled while an earlier response is queued. */
#include <arpa/inet.h>
#ifdef __APPLE__
#include <sys/event.h>
#endif
#include <netdb.h>
#include <netinet/tcp.h>
#include <openssl/ssl.h>
#include <openssl/err.h>
#include <openssl/x509v3.h>
enum {RX_LIMIT=8192, TX_LIMIT=16384, NET_MAX=4096};
enum {TLS_HELLO,READING,DELIVERED,WRITING};
typedef struct {
    int fd,phase;
    short want;
    SSL *ssl;
    int64_t token,expires;
    size_t used,sent,length,held;
    bool finish,buffered,recheck;
    unsigned char *in,*out;
} client;
typedef struct {
    resource base;
    pthread_t owner;
    int fd,port,capacity,active,high,scan,ready_count;
    int *ready;
#ifdef __APPLE__
    int kq;
    short *registered;
    struct kevent *events,*transitions;
#endif
    int64_t ttl,serial,accepted,completed,timeouts,full,tls_errors,blocked,peak_queued,queued;
    _Atomic int stopping;
    SSL_CTX *tls;
    struct pollfd *poll;
    client *conn;
} reactor;

/* Suppress SIGPIPE at the socket where supported. On Linux, bound the
   signal mask change to the calling thread and preserve any pending signal. */
#if !defined(SO_NOSIGPIPE)
typedef struct {sigset_t old,set;int armed;} pipe_guard;
static pipe_guard block_pipe(void) {
    pipe_guard g={0};
    sigemptyset(&g.set);sigaddset(&g.set,SIGPIPE);
    if(pthread_sigmask(SIG_BLOCK,&g.set,&g.old)==0) {
        sigset_t pending;
        sigpending(&pending);
        g.armed=sigismember(&pending,SIGPIPE)?1:2;
    }
    return g;
}
static void restore_pipe(pipe_guard *g) {
    int saved=errno;
    if(g->armed==2){
        struct timespec zero={0,0};
        while(sigtimedwait(&g->set,NULL,&zero)<0 && errno==EINTR){}
    }
    if(g->armed)pthread_sigmask(SIG_SETMASK,&g->old,NULL);
    errno=saved;
}
#else
typedef int pipe_guard;
static pipe_guard block_pipe(void){return 0;}
static void restore_pipe(pipe_guard *guard){(void)guard;}
#endif

static int init_fd(int fd) {
    if(fd<0)return -1;
    if(!nonblocking(fd)||fcntl(fd,F_SETFD,FD_CLOEXEC)) {close(fd);return -1;}
    no_sigpipe(fd);
    int one=1;
    setsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&one,sizeof one);
    return fd;
}
static void dispose_client(reactor *r,int index) {
    client *c=&r->conn[index];
    if(c->fd<0)return;
    if(c->ssl){
        pipe_guard g=block_pipe();
        if(c->phase==WRITING&&c->length==c->sent)SSL_shutdown(c->ssl);
        SSL_free(c->ssl);
        restore_pipe(&g);
    }
    close(c->fd);
    r->queued-=(int64_t)(c->length-c->sent);
    free(c->in);free(c->out);
    *c=(client){.fd=-1};
    r->poll[index]=(struct pollfd){.fd=-1};
#ifdef __APPLE__
    if(r->registered)r->registered[index]=0;
#endif
    r->active--;
}
static void dispose_reactor(resource *p){
    reactor *r=(reactor*)p;
    if(r->fd>=0)close(r->fd);
    if(r->conn && r->poll)for(int i=1;i<=r->capacity;i++)dispose_client(r,i);
    if(r->tls)SSL_CTX_free(r->tls);
#ifdef __APPLE__
    if(r->kq>=0)close(r->kq);
    free(r->registered);free(r->events);free(r->transitions);
#endif
    free(r->ready);free(r->poll);free(r->conn);free(r);
}
fpp_result fpp_server_new(int64_t port,int64_t cap,int64_t idle,const char *certificate,const char *key) {
    if(port<0||port>65535||cap<1||cap>NET_MAX||idle<1||idle>3600000||!!*certificate!=!!*key)
        return err(FPP_RANGE);
    reactor *r=calloc(1,sizeof *r);
    if(!r)return err(FPP_NOMEM);
    r->fd=-1;r->capacity=(int)cap;r->ttl=idle*1000000;
#ifdef __APPLE__
    r->kq=-1;
#endif
    r->owner=pthread_self();atomic_init(&r->stopping,0);
    r->conn=calloc((size_t)cap+1,sizeof(client));
    r->poll=calloc((size_t)cap+1,sizeof(struct pollfd));
    if(!r->conn||!r->poll){dispose_reactor(&r->base);return err(FPP_NOMEM);}
    for(int i=0;i<=cap;i++)r->conn[i].fd=r->poll[i].fd=-1;
    r->ready=calloc((size_t)cap+1,sizeof(int));
    if(!r->ready){dispose_reactor(&r->base);return err(FPP_NOMEM);}
#ifdef __APPLE__
    const char *transport=getenv("FPP_POLL_BACKEND");
    if(!transport || strcmp(transport,"poll")){
        r->kq=kqueue();
        if(r->kq<0||fcntl(r->kq,F_SETFD,FD_CLOEXEC)<0){dispose_reactor(&r->base);return err(FPP_SYSTEM);}
        r->registered=calloc((size_t)cap+1,sizeof(short));
        r->events=calloc((size_t)cap+1,sizeof(struct kevent));
        r->transitions=calloc(2*((size_t)cap+1),sizeof(struct kevent));
        if(!r->registered||!r->events||!r->transitions){dispose_reactor(&r->base);return err(FPP_NOMEM);}
    }
#endif
    if(*certificate) {
        r->tls=SSL_CTX_new(TLS_server_method());
        if(!r->tls||!SSL_CTX_set_min_proto_version(r->tls,TLS1_2_VERSION)||
           SSL_CTX_use_certificate_chain_file(r->tls,certificate)!=1||
           SSL_CTX_use_PrivateKey_file(r->tls,key,SSL_FILETYPE_PEM)!=1||
           SSL_CTX_check_private_key(r->tls)!=1) {
            dispose_reactor(&r->base);return err(FPP_DENIED);
        }
        SSL_CTX_set_options(r->tls,SSL_OP_NO_COMPRESSION);
    }
    r->fd=init_fd(socket(AF_INET,SOCK_STREAM,0));
    struct sockaddr_in addr={0};
    addr.sin_family=AF_INET;
    addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    addr.sin_port=htons((uint16_t)port);
    socklen_t n=sizeof addr;
    if(r->fd<0 || bind(r->fd,(struct sockaddr*)&addr,n)<0 || listen(r->fd,(int)cap)<0 ||
       getsockname(r->fd,(struct sockaddr*)&addr,&n)<0) {
        dispose_reactor(&r->base);return err(FPP_SYSTEM);
    }
    r->port=ntohs(addr.sin_port);
    r->poll[0]=(struct pollfd){r->fd,POLLIN,0};
    return publish(&r->base,EVENTS,dispose_reactor);
}
static bool owner_of(const reactor *r) {return pthread_equal(r->owner,pthread_self())!=0;}
fpp_result fpp_server_metric(int64_t id,int32_t which) {
    reactor *r=(reactor*)pin(id,EVENTS);
    if(!r)return err(FPP_INVALID);
    int64_t value=-1;
    if(owner_of(r))switch(which){
        case 0:value=r->port;break;
        case 1:value=r->active;break;
        case 2:value=r->high;break;
        case 3:value=r->accepted;break;
        case 4:value=r->completed;break;
        case 5:value=r->timeouts;break;
        case 6:value=r->full;break;
        case 7:value=r->tls_errors;break;
        case 8:value=r->blocked;break;
        case 9:value=r->queued;break;
        case 10:value=r->peak_queued;break;
    }
    unpin(&r->base);
    return value<0?err(FPP_RANGE):ok(value);
}
fpp_result fpp_server_port(int64_t id){return fpp_server_metric(id,0);}
fpp_result fpp_server_stop(int64_t id) {
    reactor *r=(reactor*)pin(id,EVENTS);
    if(!r)return err(FPP_INVALID);
    atomic_store(&r->stopping,1);
    unpin(&r->base);
    return ok(0);
}
fpp_result fpp_server_drop(int64_t id) {
    reactor *r=(reactor*)pin(id,EVENTS);
    if(!r)return err(FPP_INVALID);
    fpp_result result=owner_of(r)?retire(id,EVENTS):err(FPP_OWNER);
    unpin(&r->base);return result;
}
static void accept_ready(reactor *r){
    for(int burst=0;burst<32 && r->active<r->capacity;burst++){
        int fd=init_fd(accept(r->fd,NULL,NULL));
        if(fd<0)return;
        int i=1;
        while(i<=r->capacity&&r->conn[i].fd>=0)i++;
        if(i>r->capacity){close(fd);return;}
        client *c=&r->conn[i];
        c->in=malloc(RX_LIMIT);c->out=malloc(TX_LIMIT);
        if(!c->in||!c->out){close(fd);free(c->in);free(c->out);*c=(client){.fd=-1};return;}
        r->active++;r->accepted++;
        if(r->active>r->high)r->high=r->active;
        c->fd=fd;c->phase=READING;c->expires=ns_now()+r->ttl;
        c->want=POLLIN;
        r->poll[i]=(struct pollfd){fd,POLLIN,0};
        if(r->tls) {
            c->ssl=SSL_new(r->tls);
            if(!c->ssl||SSL_set_fd(c->ssl,fd)!=1){dispose_client(r,i);r->tls_errors++;continue;}
            c->phase=TLS_HELLO;
            SSL_set_accept_state(c->ssl);
        }
    }
}
/* Return 1 on progress, 0 when readiness must be retried, -1 on close or
   a permanent error. SSL_write retries the identical buffer after WANT. */
static int exchange(client *c,void *data,size_t count,size_t *moved,bool write_mode) {
    *moved=0;
    if(!c->ssl){
        ssize_t n=write_mode?send(c->fd,data,count,MSG_NOSIGNAL):recv(c->fd,data,count,0);
        if(n>0){*moved=(size_t)n;return 1;}
        if(n==0&&!write_mode)return -2;
        if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK||errno==EINTR)){
            c->want=write_mode?POLLOUT:POLLIN;return 0;
        }
        return -1;
    }
    pipe_guard g=block_pipe();
    ERR_clear_error();
    int status;
    if(c->phase==TLS_HELLO)status=SSL_do_handshake(c->ssl);
    else if(write_mode)status=SSL_write_ex(c->ssl,data,count,moved);
    else status=SSL_read_ex(c->ssl,data,count,moved);
    int reason=status==1?SSL_ERROR_NONE:SSL_get_error(c->ssl,status);
    restore_pipe(&g);
    if(status==1)return 1;
    if(reason==SSL_ERROR_ZERO_RETURN)return -2;
    if(reason==SSL_ERROR_WANT_READ||reason==SSL_ERROR_WANT_WRITE){
        c->want=reason==SSL_ERROR_WANT_READ?POLLIN:POLLOUT;return 0;
    }
    return -1;
}
static int transmit(reactor *r,int i){
    client *c=&r->conn[i];
    size_t sent=0;
    int rc=exchange(c,c->out+c->sent,c->length-c->sent,&sent,true);
    if(rc<0){dispose_client(r,i);return FPP_IO;}
    c->sent+=sent;r->queued-=(int64_t)sent;
    if(c->sent<c->length){r->blocked++;return 0;}
    r->completed++;
    if(c->finish||atomic_load(&r->stopping))dispose_client(r,i);
    else{
        c->sent=c->length=0;c->phase=READING;c->want=POLLIN;
        c->expires=ns_now()+r->ttl;
        c->buffered=c->used>0||c->recheck||(c->ssl&&SSL_pending(c->ssl)>0);
    }
    return 0;
}

static fpp_event net_event(reactor *r,int kind) {
    return (fpp_event){kind,r?r->active:0,0,{0,0,NULL}};
}
static size_t header_end(const unsigned char *p,size_t n){
    for(size_t j=3;j<n;j++)
        if(p[j]=='\n'&&p[j-1]=='\r'&&p[j-2]=='\n'&&p[j-3]=='\r')return j+1;
    return 0;
}
static fpp_event receive_frame(reactor *r,int i){
    client *c=&r->conn[i];
    c->buffered=false;
    size_t used=header_end(c->in,c->used);
    if(!used) {
        size_t n;
        int rc=exchange(c,c->in+c->used,RX_LIMIT-c->used,&n,false);
        if(rc<0){dispose_client(r,i);return net_event(r,NET_DISCONNECT);}
        if(rc==0)return net_event(r,NET_IDLE);
        c->used+=n;
        c->recheck=c->used==RX_LIMIT;
        used=header_end(c->in,c->used);
        if(!used){
            if(c->used==RX_LIMIT){
                r->full++;dispose_client(r,i);return net_event(r,NET_FULL);
            }
            c->want=POLLIN;c->buffered=c->ssl&&SSL_pending(c->ssl)>0;
            return net_event(r,NET_IDLE);
        }
    }
    /* Borrow from a pinned, single-owner connection until reply or the
       next poll. The public F++ layer always takes its own copy immediately. */
    fpp_bytes frame={0,(int32_t)used,c->in};
    c->held=used;
    if(r->serial>=INT64_MAX/8192) {
        dispose_client(r,i);return net_event(r,-FPP_LIMIT);
    }
    c->token=(++r->serial)*8192+i;
    c->phase=DELIVERED;c->expires=ns_now()+r->ttl;
    return (fpp_event){NET_MESSAGE,r->active,c->token,frame};
}
/* Preserve arrival order on Darwin instead of always visiting the smallest
   file-descriptor slot first. Keep poll(2) as a selectable portable path. */
static int wait_ready(reactor *r,int ms){
    r->scan=0;r->ready_count=0;
    int n;
#ifdef __APPLE__
    if(r->kq>=0){
        int changes=0;
        for(int i=0;i<=r->high;i++){
            struct pollfd *f=&r->poll[i];
            f->revents=0;
            short want=f->fd>=0?f->events:0;
            short old=r->registered[i];
            if(old==want)continue;
            int fd=i?r->conn[i].fd:r->fd;
            if(fd<0){r->registered[i]=0;continue;}
            if(old){
                struct kevent *change=&r->transitions[changes++];
                EV_SET(change,fd,old==POLLIN?EVFILT_READ:EVFILT_WRITE,EV_DELETE,0,0,(void*)(uintptr_t)i);
            }
            if(want){
                struct kevent *change=&r->transitions[changes++];
                EV_SET(change,fd,want==POLLIN?EVFILT_READ:EVFILT_WRITE,(i>0 && want==POLLIN && !r->conn[i].ssl)?EV_ADD|EV_CLEAR:EV_ADD,0,0,(void*)(uintptr_t)i);
            }
            r->registered[i]=want;
        }
        struct timespec time={0,ms*1000000L};
        n=kevent(r->kq,r->transitions,changes,r->events,r->capacity+1,&time);
        if(n<0)return -1;
        for(int j=0;j<n;j++){
            struct kevent *e=&r->events[j];
            int i=(int)(uintptr_t)e->udata;
            if(e->flags&EV_ERROR){errno=(int)e->data;return -1;}
            if(i<0||i>r->capacity||r->poll[i].fd!=(int)e->ident)continue;
            if(i>0&&!r->poll[i].revents)r->ready[r->ready_count++]=i;
            r->poll[i].revents=e->filter==EVFILT_READ?POLLIN:POLLOUT;
        }
    }else
#endif
    {
        n=poll(r->poll,(nfds_t)(r->high+1),ms);
        if(n<0)return -1;
        for(int i=1;i<=r->high;i++)if(r->poll[i].revents)r->ready[r->ready_count++]=i;
    }
    int64_t now=ns_now();
    for(int i=1;i<=r->high;i++) {
        client *c=&r->conn[i];
        if(c->fd>=0&&!r->poll[i].revents&&(c->buffered||c->expires<=now))r->ready[r->ready_count++]=i;
    }
    return n;
}

static fpp_event run_poll(reactor *r,int64_t wait_ms){
    int64_t until=deadline(wait_ms);
    if(until<0)return net_event(r,-FPP_RANGE);
    bool tried=false;
    for(;;) {
        if(fpp_cancelled())atomic_store(&r->stopping,1);
        bool drain=atomic_load(&r->stopping)!=0;
        int64_t now=ns_now();
        if(drain&&r->fd>=0) {
            close(r->fd);r->fd=-1;r->poll[0].fd=-1;
            for(int i=1;i<=r->high;i++) {
                if(r->conn[i].fd<0)continue;
                if(r->conn[i].phase==WRITING)r->conn[i].finish=true;
                else if(r->conn[i].phase!=DELIVERED)dispose_client(r,i);
            }
        }
        if(drain&&!r->active)return net_event(r,NET_SHUTDOWN);
        while(r->scan<r->ready_count){
            int i=r->ready[r->scan++];
            client *c=&r->conn[i];
            if(c->fd<0)continue;
            if(now>=c->expires){dispose_client(r,i);r->timeouts++;return net_event(r,NET_TIMEOUT);}
            if(c->phase==DELIVERED)continue;
            short events=r->poll[i].revents;
            if(!events&&!c->buffered)continue;
            if(c->phase==TLS_HELLO){
                size_t n;
                int rc=exchange(c,NULL,0,&n,false);
                if(rc<0){r->tls_errors++;dispose_client(r,i);return net_event(r,NET_TLS_ERROR);}
                if(rc==0)continue;
                c->phase=READING;c->want=POLLIN;
            }
            if(c->phase==WRITING){
                if(transmit(r,i))return net_event(r,NET_DISCONNECT);
                continue;
            }
            fpp_event event=receive_frame(r,i);
            if(event.kind!=NET_IDLE)return event;
        }
        if(tried && now>=until)return net_event(r,NET_IDLE);
        if(drain&&!r->active)return net_event(r,NET_SHUTDOWN);
        /* Poll only committed slots. All readiness bits belong to this one
           pass. No client can reserve more than one undelivered response. */
        r->poll[0].events=(!drain&&r->active<r->capacity)?POLLIN:0;
        int64_t wake=until;
        for(int i=1;i<=r->high;i++){
            client *c=&r->conn[i];
            if(c->fd<0)continue;
            r->poll[i].fd=c->phase==DELIVERED?-1:c->fd;
            r->poll[i].events=c->want;
            if(c->buffered)wake=0;
            if(c->expires<wake)wake=c->expires;
        }
        int64_t left=wake-now;
        int ms=left<=0?0:left>=10000000?10:(int)((left+999999)/1000000);
        int ready=wait_ready(r,ms);
        if(ready<0){
            if(errno==EINTR)continue;
            return net_event(r,-FPP_SYSTEM);
        }
        tried=true;
        if(!drain&&(r->poll[0].revents&POLLIN))accept_ready(r);
    }
}
fpp_event fpp_server_next(int64_t id,int64_t wait_ms) {
    reactor *r=(reactor*)pin(id,EVENTS);
    if(!r)return net_event(NULL,-FPP_INVALID);
    fpp_event e=owner_of(r)?run_poll(r,wait_ms):net_event(NULL,-FPP_OWNER);
    unpin(&r->base);
    return e;
}
fpp_result fpp_server_reply(int64_t id,int64_t token,const unsigned char *data,size_t n,int32_t final) {
    reactor *r=(reactor*)pin(id,EVENTS);
    if(!r)return err(FPP_INVALID);
    int i=(int)(token&8191);
    int rc=FPP_INVALID;
    if(!owner_of(r))rc=FPP_OWNER;
    else if(i>0&&i<=r->capacity) {
        client *c=&r->conn[i];
        if(c->fd>=0 && c->phase==DELIVERED && c->token==token) {
            if(n==0||n>TX_LIMIT){rc=FPP_RANGE;dispose_client(r,i);}
            else if(ns_now()>=c->expires){r->timeouts++;dispose_client(r,i);rc=FPP_TIMEOUT;}
            else{
                c->used-=c->held;
                if(c->used)memmove(c->in,c->in+c->held,c->used);
                c->held=0;
                memcpy(c->out,data,n);
                c->length=n;c->sent=0;c->phase=WRITING;c->want=POLLOUT;
                c->finish=final!=0;c->expires=ns_now()+r->ttl;
                r->queued+=(int64_t)n;
                if(r->queued>r->peak_queued)r->peak_queued=r->queued;
                rc=transmit(r,i);
            }
        }
    }
    unpin(&r->base);
    return status(rc,0);
}

typedef struct {resource base; pthread_t owner;client c;SSL_CTX *ctx;} outbound;
static void dispose_outbound(resource *p){
    outbound *o=(outbound*)p;
    if(o->c.ssl){
        pipe_guard g=block_pipe();
        if(SSL_is_init_finished(o->c.ssl))SSL_shutdown(o->c.ssl);
        SSL_free(o->c.ssl);restore_pipe(&g);
    }
    if(o->ctx)SSL_CTX_free(o->ctx);
    if(o->c.fd>=0)close(o->c.fd);
    free(o);
}
static int wait_net(int fd,short want,int64_t until) {
    for(;;) {
        if(fpp_cancelled())return FPP_CANCELLED;
        int64_t left=until-ns_now();
        if(left<=0)return FPP_TIMEOUT;
        struct pollfd p={fd,want,0};
        int n=poll(&p,1,left>=10000000?10:(int)((left+999999)/1000000));
        if(n>0)return 0;
        if(n<0&&errno!=EINTR)return FPP_IO;
    }
}
fpp_result fpp_connect(const char *host,int64_t port,const char *root,int64_t timeout_ms) {
    int64_t until=deadline(timeout_ms);
    if(!host||!*host||port<1||port>65535||until<0)return err(FPP_RANGE);
    struct addrinfo hints={0},*addrs=NULL;
    hints.ai_family=AF_UNSPEC;hints.ai_socktype=SOCK_STREAM;
    char service[16];
    snprintf(service,sizeof service,"%u",(unsigned)port);
    if(getaddrinfo(host,service,&hints,&addrs))return err(FPP_MISSING);
    outbound *o=calloc(1,sizeof *o);
    if(!o){freeaddrinfo(addrs);return err(FPP_NOMEM);}
    o->owner=pthread_self();o->c.fd=-1;
    int rc=FPP_IO;
    for(struct addrinfo *a=addrs;a;a=a->ai_next) {
        int fd=init_fd(socket(a->ai_family,a->ai_socktype,a->ai_protocol));
        if(fd<0)continue;
        if(connect(fd,a->ai_addr,a->ai_addrlen)==0)rc=0;
        else if(errno==EINPROGRESS){
            rc=wait_net(fd,POLLOUT,until);
            if(!rc){
                int e=0;socklen_t size=sizeof e;
                if(getsockopt(fd,SOL_SOCKET,SO_ERROR,&e,&size)<0||e)rc=FPP_IO;
            }
        }else rc=FPP_IO;
        if(!rc){o->c.fd=fd;break;}
        close(fd);
        if(rc==FPP_TIMEOUT||rc==FPP_CANCELLED)break;
    }
    freeaddrinfo(addrs);
    if(rc)goto failed;
    if(root&&*root) {
        rc=FPP_DENIED;
        o->ctx=SSL_CTX_new(TLS_client_method());
        if(!o->ctx||!SSL_CTX_set_min_proto_version(o->ctx,TLS1_2_VERSION))goto failed;
        SSL_CTX_set_verify(o->ctx,SSL_VERIFY_PEER,NULL);
        if(!strcmp(root,"system")){
            if(SSL_CTX_set_default_verify_paths(o->ctx)!=1)goto failed;
        }else if(SSL_CTX_load_verify_locations(o->ctx,root,NULL)!=1)goto failed;
        SSL *ssl=o->c.ssl=SSL_new(o->ctx);
        if(!ssl||SSL_set_fd(ssl,o->c.fd)!=1)goto failed;
        unsigned char ip[16];
        if(inet_pton(AF_INET,host,ip)==1||inet_pton(AF_INET6,host,ip)==1){
#if OPENSSL_VERSION_MAJOR >= 4
            if(!SSL_set1_ipaddr(ssl,host))goto failed;
#else
            if(X509_VERIFY_PARAM_set1_ip_asc(SSL_get0_param(ssl),host)!=1)goto failed;
#endif
        }else{
#if OPENSSL_VERSION_MAJOR >= 4
            if(!SSL_set1_dnsname(ssl,host))goto failed;
#else
            if(!SSL_set1_host(ssl,host))goto failed;
#endif
            if(!SSL_set_tlsext_host_name(ssl,host))goto failed;
        }
        o->c.phase=TLS_HELLO;
        SSL_set_connect_state(ssl);
        for(;;){
            size_t n;
            int x=exchange(&o->c,NULL,0,&n,false);
            if(x==1)break;
            if(x<0){rc=FPP_DENIED;goto failed;}
            rc=wait_net(o->c.fd,o->c.want,until);
            if(rc)goto failed;
        }
        if(SSL_get_verify_result(ssl)!=X509_V_OK){rc=FPP_DENIED;goto failed;}
    }
    o->c.phase=READING;
    return publish(&o->base,SOCKET,dispose_outbound);
failed:
    dispose_outbound(&o->base);return err(rc);
}
fpp_result fpp_net_write(int64_t id,const unsigned char *data,size_t n,int64_t timeout_ms){
    int64_t until=deadline(timeout_ms);
    if(until<0||n>MAX_CHUNK)return err(FPP_RANGE);
    outbound *o=(outbound*)pin(id,SOCKET);
    if(!o)return err(FPP_INVALID);
    int rc=pthread_equal(o->owner,pthread_self())?0:FPP_OWNER;
    size_t total=0;
    while(!rc&&total<n){
        size_t sent;
        int x=exchange(&o->c,(void*)(data+total),n-total,&sent,true);
        if(x<0){rc=FPP_IO;break;}
        total+=sent;
        if(x==0)rc=wait_net(o->c.fd,o->c.want,until);
    }
    if(rc&&rc!=FPP_OWNER)retire(id,SOCKET);
    unpin(&o->base);
    return status(rc,(int64_t)total);
}
fpp_bytes fpp_net_read(int64_t id,int64_t limit,int64_t timeout_ms) {
    int64_t until=deadline(timeout_ms);
    if(until<0||limit<1||limit>MAX_CHUNK)return bytes_error(FPP_RANGE);
    outbound *o=(outbound*)pin(id,SOCKET);
    if(!o)return bytes_error(FPP_INVALID);
    int rc=pthread_equal(o->owner,pthread_self())?0:FPP_OWNER;
    void *data=rc?NULL:malloc((size_t)limit);
    if(!rc&&!data)rc=FPP_NOMEM;
    size_t moved=0;
    while(!rc){
        int x=exchange(&o->c,data,(size_t)limit,&moved,false);
        if(x>0)break;
        if(x<0){rc=x==-2?FPP_EOF:FPP_IO;break;}
        rc=wait_net(o->c.fd,o->c.want,until);
    }
    unpin(&o->base);
    if(rc){free(data);return bytes_error(rc);}
    return bytes_owned(data,(int32_t)moved);
}
fpp_result fpp_net_close(int64_t id){
    outbound *o=(outbound*)pin(id,SOCKET);
    if(!o)return err(FPP_INVALID);
    fpp_result r=pthread_equal(o->owner,pthread_self())?retire(id,SOCKET):err(FPP_OWNER);
    unpin(&o->base);return r;
}
