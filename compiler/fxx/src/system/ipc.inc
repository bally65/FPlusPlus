/* Immutable messages may cross a bounded channel by handle. The recipient
   owns the handle after a successful send. */
typedef struct {resource base;size_t size;unsigned char data[];} parcel;
static void dispose_parcel(resource *p){free(p);}
fpp_result fpp_message_new(const unsigned char *payload,size_t n) {
    if(n>MAX_CHUNK)return err(FPP_LIMIT);
    parcel *v=malloc(sizeof *v+n);
    if(!v)return err(FPP_NOMEM);
    v->size=n;
    if(n)memcpy(v->data,payload,n);
    return publish(&v->base,PARCEL,dispose_parcel);
}
fpp_bytes fpp_message_copy(int64_t id) {
    parcel *v=(parcel*)pin(id,PARCEL);
    if(!v)return bytes_error(FPP_INVALID);
    fpp_bytes r=bytes_duplicate(v->data,v->size);
    unpin(&v->base);
    return r;
}
fpp_result fpp_message_drop(int64_t id){return retire(id,PARCEL);}

#ifndef _WIN32
#include <poll.h>
#include <spawn.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/wait.h>
#ifdef __APPLE__
#include <crt_externs.h>
#define FPP_ENVIRON (*_NSGetEnviron())
#else
extern char **environ;
#define FPP_ENVIRON environ
#endif
#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif
static void no_sigpipe(int fd) {
#ifdef SO_NOSIGPIPE
    int one=1;
    (void)setsockopt(fd,SOL_SOCKET,SO_NOSIGPIPE,&one,sizeof one);
#else
    (void)fd;
#endif
}
static bool nonblocking(int fd) {
    int old=fcntl(fd,F_GETFL);
    return old>=0 && fcntl(fd,F_SETFL,old|O_NONBLOCK)==0;
}
/* Invoke a program by absolute path. There is no implicit shell or PATH
   lookup. The argv buffer consists of zero-terminated arguments. A full
   duplex socket avoids deadlock when stdin and stdout both exceed pipe size. */
fpp_process_output fpp_run_child(const char *program,const unsigned char *args,size_t n,
        const unsigned char *input,size_t input_length,int64_t limit,int64_t timeout) {
    fpp_process_output result={FPP_RANGE,-1,{0,0,NULL}};
    int64_t until=deadline(timeout);
    if(!program||*program!='/'||n>1048576||input_length>MAX_CHUNK||limit<1||limit>MAX_CHUNK||
       until<0||(n&&args[n-1]!=0))return result;
    size_t count=0;
    for(size_t i=0;i<n;i++)count+=args[i]==0;
    if(count>4096)return result;
    char **argv=calloc(count+2,sizeof *argv);
    unsigned char *data=malloc((size_t)limit+1);
    if(!argv||!data){free(data);free(argv);result.code=FPP_NOMEM;return result;}
    argv[0]=(char*)program;
    size_t at=1;
    for(size_t i=0;i<n;i++)if(i==0||args[i-1]==0)argv[at++]=(char*)args+i;
    int ends[2]={-1,-1},rc=0;
#ifdef __linux__
    if(socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,ends))
#else
    if(socketpair(AF_UNIX,SOCK_STREAM,0,ends))
#endif
    {rc=FPP_SYSTEM;goto finish;}
    for(int i=0;i<2;i++) {
        if(ends[i]<3){
            int moved=fcntl(ends[i],F_DUPFD_CLOEXEC,3);
            if(moved<0){rc=FPP_SYSTEM;goto finish;}
            close(ends[i]);ends[i]=moved;
        }
        if(fcntl(ends[i],F_SETFD,FD_CLOEXEC)){rc=FPP_SYSTEM;goto finish;}
    }
    no_sigpipe(ends[0]);
    if(!nonblocking(ends[0])){rc=FPP_SYSTEM;goto finish;}
    posix_spawn_file_actions_t actions;
    if(posix_spawn_file_actions_init(&actions)){rc=FPP_SYSTEM;goto finish;}
    if(posix_spawn_file_actions_addclose(&actions,ends[0])||
       posix_spawn_file_actions_adddup2(&actions,ends[1],0)||
       posix_spawn_file_actions_adddup2(&actions,ends[1],1)||
       posix_spawn_file_actions_adddup2(&actions,ends[1],2)||
       posix_spawn_file_actions_addclose(&actions,ends[1]))rc=FPP_SYSTEM;
    posix_spawnattr_t attr;
    pid_t pid=-1;
    if(!rc){
        if(posix_spawnattr_init(&attr))rc=FPP_SYSTEM;
        else {
            short flags=POSIX_SPAWN_SETPGROUP;
#ifdef POSIX_SPAWN_CLOEXEC_DEFAULT
            flags|=POSIX_SPAWN_CLOEXEC_DEFAULT;
#endif
            if(posix_spawnattr_setflags(&attr,flags)||posix_spawnattr_setpgroup(&attr,0))rc=FPP_SYSTEM;
            if(!rc) {
                int code=posix_spawn(&pid,program,&actions,&attr,argv,FPP_ENVIRON);
                if(code)rc=io_code(code);
            }
            posix_spawnattr_destroy(&attr);
        }
    }
    posix_spawn_file_actions_destroy(&actions);
    if(rc)goto finish;
    close(ends[1]);ends[1]=-1;
    size_t used=0,sent=0;
    int status=0;
    bool eof=false,exited=false,input_done=false;
    while(!eof||!exited){
        if(fpp_cancelled()){rc=FPP_CANCELLED;break;}
        if(ns_now()>=until){rc=FPP_TIMEOUT;break;}
        if(!input_done&&sent==input_length){
            shutdown(ends[0],SHUT_WR);
            input_done=true;
        }
        if(!exited) {
            pid_t done=waitpid(pid,&status,WNOHANG);
            if(done==pid)exited=true;
            else if(done<0 && errno!=EINTR){rc=FPP_SYSTEM;exited=true;break;}
        }
        if(eof) {
            if(!exited)fpp_pause_ms(1);
            continue;
        }
        struct pollfd pollfd={ends[0],(short)(POLLIN|(input_done?0:POLLOUT)),0};
        int ready=poll(&pollfd,1,5);
        if(ready<0){if(errno==EINTR)continue;rc=FPP_IO;break;}
        if(!ready)continue;
        if(!input_done&&(pollfd.revents&POLLOUT)) {
            ssize_t k=send(ends[0],input+sent,input_length-sent,MSG_NOSIGNAL);
            if(k>0)sent+=(size_t)k;
            else if(k<0&&errno!=EAGAIN&&errno!=EWOULDBLOCK&&errno!=EINTR)input_done=true;
        }
        if(pollfd.revents&(POLLIN|POLLHUP|POLLERR)){
            ssize_t k=recv(ends[0],data+used,(size_t)limit+1-used,0);
            if(k==0)eof=true;
            else if(k>0) {
                used+=(size_t)k;
                if(used>(size_t)limit){rc=FPP_LIMIT;break;}
            }else if(errno!=EAGAIN&&errno!=EWOULDBLOCK&&errno!=EINTR){rc=FPP_IO;break;}
        }
    }
    if(!exited) {
        if(pid>0)kill(-pid,SIGKILL);
        while(waitpid(pid,&status,0)<0&&errno==EINTR){}
    }
    if(!rc) {
        result.exit_status=WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
        result.output=bytes_owned(data,(int32_t)used);
        data=NULL;
    }
finish:
    if(ends[0]>=0)close(ends[0]);
    if(ends[1]>=0)close(ends[1]);
    free(argv);
    free(data);
    result.code=rc;
    return result;
}
#endif
