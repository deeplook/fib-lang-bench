// x86-64 worker decimal-add kernel for the Darwin ABI.
// rdi=a, rsi=b, rdx=sum, rcx=alen, r8=blen, r9=capacity.
// Return the result length, or SIZE_MAX on capacity overflow.
.section __TEXT,__text,regular,pure_instructions
.p2align 4, 0x90
.globl __x86_64_decimal_add
__x86_64_decimal_add:
    pushq %r12
    pushq %r13
    movq %rdx, %r13
    movq %rcx, %r12
    cmpq %r8, %r12
    cmovbq %r8, %r12
    xorq %r10, %r10
    xorl %r11d, %r11d
.Lx_digit:
    cmpq %r12, %r10
    jae .Lx_carry
    movl %r11d, %eax
    cmpq %rcx, %r10
    jae .Lx_read_b
    movzbl (%rdi,%r10), %edx
    addl %edx, %eax
.Lx_read_b:
    cmpq %r8, %r10
    jae .Lx_sum
    movzbl (%rsi,%r10), %edx
    addl %edx, %eax
.Lx_sum:
    cmpl $10, %eax
    jb .Lx_no_carry
    subl $10, %eax
    movl $1, %r11d
    jmp .Lx_store
.Lx_no_carry:
    xorl %r11d, %r11d
.Lx_store:
    movb %al, (%r13,%r10)
    incq %r10
    jmp .Lx_digit
.Lx_carry:
    testl %r11d, %r11d
    je .Lx_done
    cmpq %r9, %r10
    jae .Lx_overflow
    movb %r11b, (%r13,%r10)
    incq %r10
.Lx_done:
    movq %r10, %rax
    popq %r13
    popq %r12
    retq
.Lx_overflow:
    movq $-1, %rax
    popq %r13
    popq %r12
    retq
