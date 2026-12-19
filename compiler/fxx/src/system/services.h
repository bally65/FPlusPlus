/* Transport boundary only. Protocol parsing and routing live in F++. */
#ifndef FPP_SERVICES_H
#define FPP_SERVICES_H
#include "runtime.h"
fpp_bytes fpp_random_payload(int64_t count);
int32_t fpp_equal_payloads(const unsigned char *a,size_t n,const unsigned char *b,size_t m);
enum { NET_IDLE=0, NET_MESSAGE=1, NET_TIMEOUT=2, NET_FULL=3, NET_TLS_ERROR=4,
       NET_SHUTDOWN=5, NET_DISCONNECT=6 };
typedef struct {
    int32_t kind,live;
    int64_t token;
    fpp_bytes frame;
} fpp_event;
fpp_result fpp_server_new(int64_t port,int64_t capacity,int64_t idle_ms,
                          const char *certificate,const char *key);
fpp_result fpp_server_port(int64_t id);
fpp_event fpp_server_next(int64_t id,int64_t wait_ms);
fpp_result fpp_server_reply(int64_t id,int64_t token,const unsigned char *data,size_t n,int32_t close_after);
fpp_result fpp_server_stop(int64_t id);
fpp_result fpp_server_drop(int64_t id);
fpp_result fpp_server_metric(int64_t id,int32_t which);
fpp_result fpp_connect(const char *host,int64_t port,const char *root,int64_t timeout_ms);
fpp_result fpp_net_write(int64_t id,const unsigned char *data,size_t n,int64_t timeout_ms);
fpp_bytes fpp_net_read(int64_t id,int64_t limit,int64_t timeout_ms);
fpp_result fpp_net_close(int64_t id);
fpp_result fpp_database_open(int32_t type,const char *address,const char *db,const char *user,int32_t port);
fpp_result fpp_database_exec(int64_t id,const char *statement,const unsigned char *params,size_t n);
fpp_bytes fpp_database_one(int64_t id,const char *statement,const unsigned char *params,size_t n);
fpp_result fpp_database_close(int64_t id);
#endif
