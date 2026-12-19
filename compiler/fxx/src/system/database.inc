/* Text parameters are distinct from SQL. SQLite and PostgreSQL have separate
   placeholder syntax. A connection belongs to one event-loop thread. */
#ifndef FPP_LOCAL_SERVICES
#include <libpq-fe.h>
#endif
#include <sqlite3.h>
#include <stdio.h>
#include <ctype.h>
typedef struct {
    resource base;
    pthread_t owner;
    sqlite3 *lite;
    sqlite3_stmt *saved;
#ifndef FPP_LOCAL_SERVICES
    PGconn *pg;
#endif
} database;
static void dispose_db(resource *p) {
    database *db=(database*)p;
    if(db->saved)sqlite3_finalize(db->saved);
    if(db->lite)sqlite3_close_v2(db->lite);
#ifndef FPP_LOCAL_SERVICES
    if(db->pg)PQfinish(db->pg);
#endif
    free(db);
}
fpp_result fpp_database_open(int32_t type,const char *address,const char *db_name,const char *user,int32_t port){
    if((type!=1&&type!=2)||!*address)return err(FPP_RANGE);
    database *db=calloc(1,sizeof *db);
    if(!db)return err(FPP_NOMEM);
    db->owner=pthread_self();
    int rc=0;
    if(type==1){
        int flags=SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE|SQLITE_OPEN_NOMUTEX;
#ifdef SQLITE_OPEN_NOFOLLOW
        flags|=SQLITE_OPEN_NOFOLLOW;
#endif
        if(sqlite3_open_v2(address,&db->lite,flags,NULL)!=SQLITE_OK)rc=FPP_IO;
        else {
            sqlite3_busy_timeout(db->lite,1000);
            sqlite3_limit(db->lite,SQLITE_LIMIT_LENGTH,MAX_CHUNK);
#ifdef SQLITE_DBCONFIG_DEFENSIVE
            sqlite3_db_config(db->lite,SQLITE_DBCONFIG_DEFENSIVE,1,NULL);
#endif
        }
    }else{
#ifdef FPP_LOCAL_SERVICES
        (void)db_name;(void)user;(void)port;
        rc=FPP_RANGE;
#else
        if(*address!='/'||strchr(address,',')||!*db_name||!*user||port<1||port>65535)rc=FPP_RANGE;
        else{
            char port_text[16];snprintf(port_text,sizeof port_text,"%d",port);
            const char *keys[]={"host","port","dbname","user","connect_timeout","options","application_name",NULL};
            const char *vals[]={address,port_text,db_name,user,"3","-c statement_timeout=2000 -c lock_timeout=1000","fpp-test",NULL};
            db->pg=PQconnectdbParams(keys,vals,0);
            if(!db->pg||PQstatus(db->pg)!=CONNECTION_OK)rc=FPP_IO;
        }
#endif
    }
    if(rc){dispose_db(&db->base);return err(rc);}
    return publish(&db->base,DB,dispose_db);
}
static fpp_bytes query_sqlite(database *db,const char *sql,int count,const char **params,bool scalar) {
    sqlite3_stmt *stmt=NULL;
    const char *rest=NULL;
    int rc=SQLITE_OK;
    fpp_bytes result=bytes_error(FPP_IO);
    if(scalar&&db->saved&&strcmp(sqlite3_sql(db->saved),sql)==0)stmt=db->saved;
    else {
        rc=sqlite3_prepare_v3(db->lite,sql,-1,scalar?SQLITE_PREPARE_PERSISTENT:0,&stmt,&rest);
        if(rc!=SQLITE_OK||!stmt)goto done;
        while(*rest&&isspace((unsigned char)*rest))rest++;
        if(*rest){result=bytes_error(FPP_RANGE);goto done;}
        if(scalar&&sqlite3_stmt_readonly(stmt)&&sqlite3_sql(stmt)){
            if(db->saved)sqlite3_finalize(db->saved);
            db->saved=stmt;
        }
    }
    if(count!=sqlite3_bind_parameter_count(stmt)){result=bytes_error(FPP_RANGE);goto done;}
    for(int i=0;i<count;i++)
        if(sqlite3_bind_text(stmt,i+1,params[i],-1,SQLITE_TRANSIENT)!=SQLITE_OK)goto done;
    if(sqlite3_column_count(stmt)!=(scalar?1:0)){result=bytes_error(FPP_RANGE);goto done;}
    rc=sqlite3_step(stmt);
    if(!scalar&&rc==SQLITE_DONE)result=bytes_error(0);
    else if(scalar && rc==SQLITE_DONE)result=bytes_error(FPP_NO_ROW);
    else if(scalar && rc==SQLITE_ROW){
        if(sqlite3_column_type(stmt,0)==SQLITE_NULL){result=bytes_error(FPP_NO_ROW);goto done;}
        const void *value=sqlite3_column_blob(stmt,0);
        int n=sqlite3_column_bytes(stmt,0);
        if(!value && n>0)goto done;
        result=bytes_duplicate(value,(size_t)n);
        rc=sqlite3_step(stmt);
        if(rc!=SQLITE_DONE){
            fpp_bytes_release(result.data);
            result=bytes_error(rc==SQLITE_ROW?FPP_RANGE:FPP_IO);
        }
    }
done:
    if(stmt&&stmt==db->saved){
        sqlite3_reset(stmt);
        sqlite3_clear_bindings(stmt);
    }else if(stmt)sqlite3_finalize(stmt);
    return result;
}
#ifndef FPP_LOCAL_SERVICES
static fpp_bytes query_pg(database *db,const char *sql,int count,const char **params,bool scalar){
    PGresult *result=PQexecParams(db->pg,sql,count,NULL,params,NULL,NULL,0);
    if(!result)return bytes_error(FPP_IO);
    ExecStatusType state=PQresultStatus(result);
    fpp_bytes out=bytes_error(FPP_IO);
    if(!scalar&&state==PGRES_COMMAND_OK)out=bytes_error(0);
    else if(scalar&&state==PGRES_TUPLES_OK){
        if(PQnfields(result)!=1||PQntuples(result)>1)out=bytes_error(FPP_RANGE);
        else if(PQntuples(result)==0||PQgetisnull(result,0,0))out=bytes_error(FPP_NO_ROW);
        else out=bytes_duplicate(PQgetvalue(result,0,0),(size_t)PQgetlength(result,0,0));
    }
    PQclear(result);
    return out;
}
#endif
static fpp_bytes execute_database(int64_t id,const char *sql,const unsigned char *args,size_t n,bool one){
    if(n>MAX_CHUNK || (n&&args[n-1]!=0) || !*sql)return bytes_error(FPP_RANGE);
    const char *params[128];
    int count=0;
    for(size_t i=0;i<n;i++){
        if(i==0||args[i-1]==0){
            if(count>=128)return bytes_error(FPP_LIMIT);
            params[count++]=(const char*)args+i;
        }
    }
    database *db=(database*)pin(id,DB);
    if(!db)return bytes_error(FPP_INVALID);
    fpp_bytes result=bytes_error(FPP_OWNER);
    if(pthread_equal(db->owner,pthread_self())){
        if(db->lite)result=query_sqlite(db,sql,count,params,one);
#ifndef FPP_LOCAL_SERVICES
        else result=query_pg(db,sql,count,params,one);
#endif
    }
    unpin(&db->base);
    return result;
}
fpp_result fpp_database_exec(int64_t id,const char *sql,const unsigned char *args,size_t n) {
    fpp_bytes r=execute_database(id,sql,args,n,false);
    return status(r.code,0);
}
fpp_bytes fpp_database_one(int64_t id,const char *sql,const unsigned char *args,size_t n) {
    return execute_database(id,sql,args,n,true);
}
fpp_result fpp_database_close(int64_t id) {
    database *db=(database*)pin(id,DB);
    if(!db)return err(FPP_INVALID);
    fpp_result r=pthread_equal(db->owner,pthread_self())?retire(id,DB):err(FPP_OWNER);
    unpin(&db->base);return r;
}
