/* Same in-memory SQLite statement and temporary data as the F++ server.
   Caller serializes one connection. The value is copied before finalize. */
#include <sqlite3.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
static sqlite3 *db;
static sqlite3_stmt *stmt;
void bench_init(void) {
    int e=sqlite3_open_v2(":memory:",&db,SQLITE_OPEN_CREATE|SQLITE_OPEN_READWRITE|SQLITE_OPEN_NOMUTEX,NULL);
    assert(e==0);
    assert(sqlite3_exec(db,"CREATE TEMPORARY TABLE items(id TEXT PRIMARY KEY,label TEXT NOT NULL);BEGIN",NULL,NULL,NULL)==0);
    for(int i=0;i<128;i++) {
        char sql[144],value[32];
        if(i)snprintf(value,sizeof value,"item-%d",i);
        else strcpy(value,"弦振動");
        snprintf(sql,sizeof sql,"INSERT INTO items VALUES('%d','%s')",i,value);
        assert(sqlite3_exec(db,sql,NULL,NULL,NULL)==0);
    }
    assert(sqlite3_exec(db,"COMMIT",NULL,NULL,NULL)==0);
}
int bench_lookup(const char *id,int length,char *out) {
    int n=-1;
    if(!stmt && sqlite3_prepare_v3(db,"SELECT json_object('id',id,'label',label) FROM items WHERE id=?1",-1,SQLITE_PREPARE_PERSISTENT,&stmt,NULL)!=SQLITE_OK)return -2;
    if(sqlite3_bind_text(stmt,1,id,length,SQLITE_TRANSIENT)==SQLITE_OK && sqlite3_step(stmt)==SQLITE_ROW){
        n=sqlite3_column_bytes(stmt,0);
        if(n<=255 && n>=0)memcpy(out,sqlite3_column_text(stmt,0),(size_t)n);
        else n=-2;
        if(sqlite3_step(stmt)!=SQLITE_DONE)n=-2;
    }
    sqlite3_reset(stmt);
    sqlite3_clear_bindings(stmt);
    return n;
}
