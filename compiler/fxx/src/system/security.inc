/* Delegate to the installed provider. Report failure without returning any
   partially produced bytes. Output ownership follows the other byte APIs. */
#include <openssl/crypto.h>
#include <openssl/rand.h>
fpp_bytes fpp_random_payload(int64_t count) {
    if(count<0 || count>MAX_CHUNK)return bytes_error(FPP_RANGE);
    if(!count)return bytes_owned(NULL,0);
    unsigned char *bytes=malloc((size_t)count);
    if(!bytes)return bytes_error(FPP_NOMEM);
    if(RAND_bytes(bytes,(int)count)!=1) {
        OPENSSL_cleanse(bytes,(size_t)count);
        free(bytes);
        return bytes_error(FPP_SYSTEM);
    }
    return bytes_owned(bytes,(int32_t)count);
}
int32_t fpp_equal_payloads(const unsigned char *a,size_t n,const unsigned char *b,size_t m) {
    if(n!=m)return 0;
    return n==0 || CRYPTO_memcmp(a,b,n)==0;
}
