#define _DARWIN_C_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef USE_ASM_KERNEL
#if defined(USE_ARM64_KERNEL)
extern uint64_t _arm64_decimal_add(const uint8_t *, const uint8_t *, uint8_t *, size_t, size_t, size_t);
#define DECIMAL_ADD _arm64_decimal_add
#elif defined(USE_X86_64_KERNEL)
extern uint64_t _x86_64_decimal_add(const uint8_t *, const uint8_t *, uint8_t *, size_t, size_t, size_t);
#define DECIMAL_ADD _x86_64_decimal_add
#else
#error "select USE_ARM64_KERNEL or USE_X86_64_KERNEL with USE_ASM_KERNEL"
#endif
#endif

static uint64_t parse(const char *s, int allow_zero) {
    char *end; errno=0; unsigned long long v=strtoull(s,&end,10);
    if (errno || !*s || *end || s[0]<'0' || s[0]>'9' || (!allow_zero && v==0)) { fprintf(stderr,"invalid parameter\n"); exit(2); }
    return (uint64_t)v;
}
static int same(const uint8_t *d,size_t len,const char *o,size_t olen) {
    if(len!=olen) return 0;
    for(size_t i=0;i<len;i++) if(d[len-1-i]!=(uint8_t)(o[i]-'0')) return 0;
    return 1;
}
static uint64_t now_ns(void) { struct timespec t; if(clock_gettime(CLOCK_MONOTONIC,&t)) {perror("clock_gettime");exit(2);} return (uint64_t)t.tv_sec*1000000000u+t.tv_nsec; }
int main(int argc,char **argv) {
 if(argc!=6){fprintf(stderr,"usage: worker INDEX CAPACITY RUNS WARMUPS ORACLE_FILE\n");return 2;}
 uint64_t n=parse(argv[1],1), cap64=parse(argv[2],0), runs=parse(argv[3],0), warms=parse(argv[4],1);
 if(cap64<32 || (cap64&(cap64-1)) || cap64>SIZE_MAX || n>SIZE_MAX){fprintf(stderr,"invalid capacity/index\n");return 2;}
 size_t cap=(size_t)cap64; FILE *f=fopen(argv[5],"rb"); if(!f){perror("oracle");return 2;} if(fseek(f,0,SEEK_END)){perror("oracle");return 2;} long ol=ftell(f); rewind(f); if(ol<1){fprintf(stderr,"bad oracle\n");return 2;} char *oracle=malloc((size_t)ol+1); if(!oracle||fread(oracle,1,(size_t)ol,f)!=(size_t)ol){fprintf(stderr,"oracle read failed\n");return 2;} fclose(f); oracle[ol]=0;
 for(long i=0;i<ol;i++) if(oracle[i]<'0'||oracle[i]>'9'){fprintf(stderr,"bad oracle\n");return 2;}
 uint8_t *a=malloc(cap),*b=malloc(cap),*c=malloc(cap); uint64_t *samples=malloc(runs*sizeof(uint64_t)); if(!a||!b||!c||!samples){fprintf(stderr,"allocation failed\n");return 2;}
 size_t al,bl;
 for(uint64_t iteration=0;iteration<warms+runs;iteration++) {
  memset(a,0,cap);memset(b,0,cap);memset(c,0,cap); a[0]=0;b[0]=1;al=bl=1;
  uint64_t start=0,end=0;
  if(iteration>=warms) start=now_ns();
  for(uint64_t step=0;step<n;step++) {
   size_t len=al>bl?al:bl;
#ifdef USE_ASM_KERNEL
   size_t next=(size_t)DECIMAL_ADD(a,b,c,al,bl,cap);
   if(next==SIZE_MAX){fprintf(stderr,"capacity exceeded\n");return 2;}
   len=next;
#else
   unsigned carry=0;
   for(size_t i=0;i<len;i++){ unsigned v=carry+(i<al?a[i]:0)+(i<bl?b[i]:0); carry=v>=10; c[i]=(uint8_t)(v-(carry?10:0)); }
   if(carry){if(len>=cap){fprintf(stderr,"capacity exceeded\n");return 2;}c[len++]=(uint8_t)carry;}
#endif
   uint8_t *old=a;a=b;b=c;c=old;al=bl;bl=len;
  }
  if(iteration>=warms) end=now_ns();
  if(!same(a,al,oracle,(size_t)ol)){fprintf(stderr,"oracle mismatch at iteration %" PRIu64 "\n",iteration);return 2;}
  if(iteration>=warms)samples[iteration-warms]=end-start;
 }
 printf("{\"samples_ns\":[");for(uint64_t i=0;i<runs;i++)printf("%s%" PRIu64,i?",":"",samples[i]);
 printf("],\"result\":\"");for(size_t i=al;i>0;i--)putchar('0'+a[i-1]);
 printf("\",\"capacity\":%zu,\"verified_iterations\":%" PRIu64 ",\"buffer_growths\":0,\"clock\":\"clock_gettime(CLOCK_MONOTONIC)\"}\n",cap,runs+warms);
 return 0;
}
