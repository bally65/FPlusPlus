/* Regular files and directory iterators. New output is exclusive. */
#ifndef _WIN32
#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#endif
enum {MAX_CHUNK=16777216};
static _Atomic int64_t byte_payloads;

#ifndef _WIN32
static int io_code(int code) {
    switch(code) {
    case ENOENT:return FPP_MISSING;
    case EEXIST:return FPP_EXISTS;
    case EACCES:case EPERM:case ELOOP:return FPP_DENIED;
    case ENAMETOOLONG:case EINVAL:case EISDIR:return FPP_RANGE;
    case ENOMEM:return FPP_NOMEM;
    default:return FPP_IO;
    }
}
#endif
static fpp_bytes bytes_error(int code){return (fpp_bytes){code,0,NULL};}
static fpp_bytes bytes_owned(void *payload,int32_t n) {
    if(payload)atomic_fetch_add(&byte_payloads,1);
    return (fpp_bytes){0,n,payload};
}
static fpp_bytes bytes_duplicate(const void *src,size_t n) {
    if(n>MAX_CHUNK)return bytes_error(FPP_LIMIT);
    void *payload=n?malloc(n):NULL;
    if(n&&!payload)return bytes_error(FPP_NOMEM);
    if(n)memcpy(payload,src,n);
    return bytes_owned(payload,(int32_t)n);
}
void fpp_bytes_release(void *p) {
    if(p) {atomic_fetch_sub(&byte_payloads,1);free(p);}
}
int64_t fpp_bytes_in_use(void){return atomic_load(&byte_payloads);}

#ifndef _WIN32
typedef struct {
    resource base;
    pthread_mutex_t lock;
    int fd;
    bool output;
} file_stream;
static void dispose_stream(resource *p) {
    file_stream *f=(file_stream*)p;
    if(f->fd>=0)close(f->fd);
    pthread_mutex_destroy(&f->lock);
    free(f);
}
fpp_result fpp_file_open(const char *path,int32_t create) {
    if(!path||!*path||(create!=0&&create!=1))return err(FPP_RANGE);
    file_stream *s=calloc(1,sizeof *s);
    if(!s)return err(FPP_NOMEM);
    if(pthread_mutex_init(&s->lock,NULL)){free(s);return err(FPP_SYSTEM);}
    int flags=O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK|(create?O_WRONLY|O_CREAT|O_EXCL:O_RDONLY);
    s->fd=open(path,flags,0600);
    if(s->fd<0) {
        int code=io_code(errno);dispose_stream(&s->base);return err(code);
    }
    struct stat st;
    if(fstat(s->fd,&st)<0 || !S_ISREG(st.st_mode)){
        dispose_stream(&s->base);return err(FPP_RANGE);
    }
    s->output=create!=0;
    return publish(&s->base,STREAM,dispose_stream);
}
fpp_result fpp_file_close(int64_t id) {
    file_stream *s=(file_stream*)pin(id,STREAM);
    if(!s)return err(FPP_INVALID);
    pthread_mutex_lock(&s->lock);
    fpp_result r=retire(id,STREAM);
    if(!r.code && s->fd>=0){
        int rc=close(s->fd);
        s->fd=-1;
        if(rc)r=err(FPP_IO);
    }
    pthread_mutex_unlock(&s->lock);
    unpin(&s->base);
    return r;
}
fpp_bytes fpp_file_read(int64_t id,int64_t count) {
    if(count<1||count>MAX_CHUNK)return bytes_error(FPP_RANGE);
    file_stream *s=(file_stream*)pin(id,STREAM);
    if(!s)return bytes_error(FPP_INVALID);
    fpp_bytes result;
    pthread_mutex_lock(&s->lock);
    if(s->fd<0)result=bytes_error(FPP_CLOSED);
    else if(s->output)result=bytes_error(FPP_DENIED);
    else{
        void *data=malloc((size_t)count);
        if(!data)result=bytes_error(FPP_NOMEM);
        else{
            ssize_t n;
            do{n=read(s->fd,data,(size_t)count);}while(n<0&&errno==EINTR);
            if(n>0)result=bytes_owned(data,(int32_t)n);
            else {result=bytes_error(n?io_code(errno):FPP_EOF);free(data);}
        }
    }
    pthread_mutex_unlock(&s->lock);
    unpin(&s->base);
    return result;
}
fpp_result fpp_file_write(int64_t id,const unsigned char *data,size_t count) {
    if(count>MAX_CHUNK)return err(FPP_RANGE);
    file_stream *s=(file_stream*)pin(id,STREAM);
    if(!s)return err(FPP_INVALID);
    size_t offset=0;
    int code=FPP_OK;
    pthread_mutex_lock(&s->lock);
    if(s->fd<0)code=FPP_CLOSED;
    else if(!s->output)code=FPP_DENIED;
    else while(offset<count) {
        ssize_t n=write(s->fd,data+offset,count-offset);
        if(n<0&&errno==EINTR)continue;
        if(n<=0){code=FPP_IO;break;}
        offset+=(size_t)n;
    }
    pthread_mutex_unlock(&s->lock);
    unpin(&s->base);
    return status(code,(int64_t)offset);
}
fpp_result fpp_file_seek(int64_t id,int64_t pos) {
    if(pos<0)return err(FPP_RANGE);
    file_stream *s=(file_stream*)pin(id,STREAM);
    if(!s)return err(FPP_INVALID);
    pthread_mutex_lock(&s->lock);
    off_t at=s->fd>=0?lseek(s->fd,(off_t)pos,SEEK_SET):(off_t)-1;
    pthread_mutex_unlock(&s->lock);
    unpin(&s->base);
    return at<0?err(FPP_IO):ok(at);
}
fpp_result fpp_path_info(const char *path,int32_t field) {
    struct stat st;
    if(lstat(path,&st)<0)return err(io_code(errno));
    switch(field){
      case 0:return ok(st.st_size);
      case 1:return ok(st.st_mode & 0777);
      case 2:return ok(S_ISREG(st.st_mode)?1:S_ISDIR(st.st_mode)?2:S_ISLNK(st.st_mode)?3:0);
      default:return err(FPP_RANGE);
    }
}

typedef struct {resource base;pthread_mutex_t lock;DIR *dir;} folder;
static void dispose_folder(resource *p) {
    folder *f=(folder*)p;
    if(f->dir)closedir(f->dir);
    pthread_mutex_destroy(&f->lock);
    free(f);
}
fpp_result fpp_folder_new(const char *path) {
    return mkdir(path,0700)?err(io_code(errno)):ok(0);
}
fpp_result fpp_folder_open(const char *path) {
    folder *f=calloc(1,sizeof *f);
    if(!f)return err(FPP_NOMEM);
    if(pthread_mutex_init(&f->lock,NULL)){free(f);return err(FPP_SYSTEM);}
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_DIRECTORY|O_NOFOLLOW);
    if(fd<0){int code=io_code(errno);dispose_folder(&f->base);return err(code);}
    f->dir=fdopendir(fd);
    if(!f->dir) {
        int code=io_code(errno);close(fd);dispose_folder(&f->base);return err(code);
    }
    return publish(&f->base,FOLDER,dispose_folder);
}
fpp_bytes fpp_folder_next(int64_t id){
    folder *f=(folder*)pin(id,FOLDER);
    if(!f)return bytes_error(FPP_INVALID);
    fpp_bytes r;
    pthread_mutex_lock(&f->lock);
    for(;;) {
        errno=0;
        struct dirent *e=readdir(f->dir);
        if(!e){r=bytes_error(errno?io_code(errno):FPP_EOF);break;}
        if(!strcmp(e->d_name,".")||!strcmp(e->d_name,".."))continue;
        r=bytes_duplicate(e->d_name,strlen(e->d_name));break;
    }
    pthread_mutex_unlock(&f->lock);
    unpin(&f->base);return r;
}
fpp_result fpp_folder_close(int64_t id){return retire(id,FOLDER);}
#endif
