/* Low-level OS boundary used only by --system. Never expose a raw resource
   pointer to a safe F++ operation. See docs/runtime.md for ownership rules. */
#ifndef FPP_SYSTEM_RUNTIME_H
#define FPP_SYSTEM_RUNTIME_H
#include <stdint.h>
#include <stddef.h>
typedef struct { int32_t code; int64_t value; } fpp_result;
typedef struct { int32_t code; double value; } fpp_real_result;
typedef struct { int64_t inbox,outbox,context,index; } fpp_work;
typedef int64_t (*fpp_worker)(fpp_work);
enum {
    FPP_OK=0, FPP_INVALID=1, FPP_LIMIT=2, FPP_NOMEM=3, FPP_CLOSED=4,
    FPP_TIMEOUT=5, FPP_CANCELLED=6, FPP_BUSY=7, FPP_SYSTEM=8, FPP_RANGE=9,
    FPP_OWNER=10, FPP_OVERFLOW=11, FPP_EOF=12, FPP_IO=13, FPP_MISSING=14, FPP_EXISTS=15, FPP_DENIED=16, FPP_NO_ROW=17
};
void *fpp_trace_address(void);
fpp_result fpp_memory_new(int64_t bytes,int64_t alignment,int32_t reuse);
fpp_result fpp_memory_drop(int64_t id);
fpp_result fpp_memory_get(int64_t id,int64_t offset);
fpp_result fpp_memory_set(int64_t id,int64_t offset,int64_t value);
fpp_real_result fpp_real_get(int64_t id,int64_t offset);
fpp_result fpp_real_set(int64_t id,int64_t offset,double value);
fpp_result fpp_memory_info(int64_t id,int32_t property);
fpp_result fpp_memory_limit(int64_t bytes);
fpp_result fpp_pool_clear(void);
int64_t fpp_counter(int32_t property);
fpp_result fpp_atomic_create(int64_t initial);
fpp_result fpp_atomic_add(int64_t id,int64_t change);
fpp_result fpp_atomic_swap(int64_t id,int64_t expected,int64_t desired);
fpp_result fpp_atomic_drop(int64_t id);
fpp_result fpp_channel_create(int64_t capacity);
fpp_result fpp_channel_send(int64_t id,int64_t x,int64_t timeout);
fpp_result fpp_channel_receive(int64_t id,int64_t timeout);
fpp_result fpp_channel_count(int64_t id);
fpp_result fpp_channel_close(int64_t id);
fpp_result fpp_channel_drop(int64_t id);
fpp_result fpp_mutex_create(void);
fpp_result fpp_mutex_lock(int64_t id,int64_t timeout);
fpp_result fpp_mutex_unlock(int64_t id);
fpp_result fpp_mutex_drop(int64_t id);
fpp_result fpp_task_create(fpp_worker worker,fpp_work work);
fpp_result fpp_task_join(int64_t id,int64_t timeout);
fpp_result fpp_task_cancel(int64_t id);
int32_t fpp_cancelled(void);
fpp_result fpp_pause_ms(int64_t ms);
typedef struct {int32_t code,count; void *data;} fpp_bytes;
void fpp_bytes_release(void *p);
fpp_result fpp_file_open(const char *path,int32_t create);
fpp_result fpp_file_close(int64_t id);
fpp_result fpp_file_write(int64_t id,const unsigned char *data,size_t n);
fpp_bytes fpp_file_read(int64_t id,int64_t count);
fpp_result fpp_file_seek(int64_t id,int64_t pos);
fpp_result fpp_path_info(const char *path,int32_t field);
fpp_result fpp_folder_new(const char *path);
fpp_result fpp_folder_open(const char *path);
fpp_bytes fpp_folder_next(int64_t id);
fpp_result fpp_folder_close(int64_t id);
int64_t fpp_bytes_in_use(void);
fpp_result fpp_message_new(const unsigned char *payload,size_t size);
fpp_bytes fpp_message_copy(int64_t id);
fpp_result fpp_message_drop(int64_t id);
typedef struct {int32_t code,exit_status;fpp_bytes output;} fpp_process_output;
fpp_process_output fpp_run_child(const char *program,const unsigned char *arguments,size_t arg_length,
                                  const unsigned char *input,size_t input_length,int64_t limit,int64_t timeout);
int64_t fpp_now_ns(void);
#endif
