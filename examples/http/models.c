/* C11 or C++17 with libcurl; stdout receives the active-model JSON list. */
#include <curl/curl.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
int main(void) {
    const char *token=getenv("UAIREG_TOKEN");
    char auth[4096];
    if (!token || strlen(token)>4000 || strpbrk(token,"\r\n")) return 1;
    snprintf(auth,sizeof auth,"Authorization: Bearer %s",token);
    CURL *c=curl_easy_init();
    if(!c) return 1;
    struct curl_slist *headers=curl_slist_append(NULL,auth);
    curl_easy_setopt(c,CURLOPT_URL,"https://registry.example/v1/runtime/models?app=portal&channel=chat");
    curl_easy_setopt(c,CURLOPT_TIMEOUT,15L);
    curl_easy_setopt(c,CURLOPT_HTTPHEADER,headers);
    curl_easy_setopt(c,CURLOPT_FAILONERROR,1L);
    CURLcode status=curl_easy_perform(c);
    long code=0;
    curl_easy_getinfo(c,CURLINFO_RESPONSE_CODE,&code);
    curl_slist_free_all(headers);
    curl_easy_cleanup(c);
    return status==CURLE_OK && code==200 ? 0 : 1;
}
