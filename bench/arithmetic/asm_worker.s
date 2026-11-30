// ARM64 worker using a native AArch64 decimal-add kernel called once per step.
.section __TEXT,__text,regular,pure_instructions
.p2align 2
.globl __arm64_decimal_add
__arm64_decimal_add:
    // x0=a x1=b x2=sum x3=alen x4=blen x5=capacity; returns length in x0, -1 overflow
    cmp x3,x4
    csel x6,x3,x4,hs
    mov x7,#0
    mov x8,#0
Lkern:
    cmp x7,x6
    b.hs Lcarry
    mov w9,#0
    cmp x7,x3
    b.hs Lkb
    ldrb w9,[x0,x7]
Lkb:
    mov w10,#0
    cmp x7,x4
    b.hs Lksum
    ldrb w10,[x1,x7]
Lksum:
    add w8,w8,w9
    add w8,w8,w10
    cmp w8,#10
    sub w9,w8,#10
    csel w9,w9,w8,hs
    cset w8,hs
    strb w9,[x2,x7]
    add x7,x7,#1
    b Lkern
Lcarry:
    cbz w8,Lkdone
    cmp x7,x5
    b.hs Lkfail
    strb w8,[x2,x7]
    add x7,x7,#1
Lkdone:
    mov x0,x7
    ret
Lkfail:
    mov x0,#-1
    ret
