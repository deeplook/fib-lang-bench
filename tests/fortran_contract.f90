! Internal checks for src/fortran/fib_digits.f90, built and run by
! tests/test_native_contracts.py. Prints "FortranContract: N checks passed".
program fortran_contract
  use, intrinsic :: iso_fortran_env, only: int64, error_unit
  use fib_digits
  implicit none
  integer :: checks = 0, status
  integer(int64) :: hi, lo, n
  type(digit_state) :: state, fixed, tiny
  character(len=:), allocatable :: text
  integer(int64), parameter :: values(8) = [0_int64, 1_int64, 2_int64, 10_int64, &
                                             150_int64, 151_int64, 300_int64, 1000_int64]
  integer(int64), parameter :: reuse(5) = [1000_int64, 0_int64, 1_int64, 2_int64, 10_int64]
  integer :: i

  ! uint64 parsing into 32-bit halves.
  call expect_parse('0', 0_int64, 0_int64)
  call expect_parse('000', 0_int64, 0_int64)
  call expect_parse('4294967295', 0_int64, 4294967295_int64)
  call expect_parse('4294967296', 1_int64, 0_int64)
  call expect_parse('18446744073709551615', 4294967295_int64, 4294967295_int64)
  call expect_parse('0018446744073709551615', 4294967295_int64, 4294967295_int64)
  call parse_index('18446744073709551616', hi, lo, status)
  call check(status == ERROR_INDEX, 'overflow by one')
  call parse_index('99999999999999999999x', hi, lo, status)
  call check(status == ERROR_INDEX, 'overflow before invalid character')
  call parse_index('12x', hi, lo, status)
  call check(status == ERROR_INPUT, 'invalid character')
  call parse_index('', hi, lo, status)
  call check(status == ERROR_INPUT, 'empty')

  ! Growing state: values and growth count.
  do i = 1, size(values)
    call state_init(state, 32_int64, .true., status)
    call state_run(state, values(i), status)
    call check(status == OK, 'run')
    call state_text(state, text, status)
    call check(text == oracle(values(i)), 'value')
  end do
  call state_init(state, 32_int64, .true., status)
  call state_run(state, 1000_int64, status)
  call check(state%capacity == 256 .and. state%buffer_growths == 3, 'growth count')

  ! Preallocated reuse without growth, and the capacity error.
  call state_init(fixed, 4096_int64, .false., status)
  do i = 1, 5
    n = reuse(i)
    call state_reset(fixed)
    call state_run(fixed, n, status)
    call state_text(fixed, text, status)
    call check(text == oracle(n), 'reuse')
    call check(fixed%capacity == 4096 .and. fixed%buffer_growths == 0, 'no growth')
  end do
  call state_init(tiny, 32_int64, .false., status)
  call state_run(tiny, 1000_int64, status)
  call check(status == ERROR_CAPACITY, 'capacity error')

  ! Running in two parts equals running once.
  call state_init(state, 32_int64, .true., status)
  call state_run(state, 600_int64, status)
  call state_run(state, 400_int64, status)
  call state_text(state, text, status)
  call check(text == oracle(1000_int64), 'split run')

  print '(a, i0, a)', 'FortranContract: ', checks, ' checks passed'

contains

  subroutine check(condition, label)
    logical, intent(in) :: condition
    character(len=*), intent(in) :: label
    if (.not. condition) then
      write(error_unit, '(2a)') 'FAILED: ', label
      stop 1
    end if
    checks = checks + 1
  end subroutine check

  subroutine expect_parse(input, want_hi, want_lo)
    character(len=*), intent(in) :: input
    integer(int64), intent(in) :: want_hi, want_lo
    call parse_index(input, hi, lo, status)
    call check(status == OK .and. hi == want_hi .and. lo == want_lo, 'parse ' // input)
  end subroutine expect_parse

  ! Independent decimal-string addition, most significant digit first.
  function oracle(count) result(a)
    integer(int64), intent(in) :: count
    character(len=:), allocatable :: a, b, next
    integer(int64) :: step
    integer :: i, j, carry, digit
    character(len=1024) :: buffer
    integer :: k
    a = '0'
    b = '1'
    do step = 1, count
      carry = 0
      i = len(a)
      j = len(b)
      k = len(buffer)
      do while (i > 0 .or. j > 0 .or. carry > 0)
        digit = carry
        if (i > 0) digit = digit + ichar(a(i:i)) - 48
        if (j > 0) digit = digit + ichar(b(j:j)) - 48
        carry = digit / 10
        buffer(k:k) = achar(48 + mod(digit, 10))
        k = k - 1
        i = i - 1
        j = j - 1
      end do
      next = buffer(k + 1:)
      a = b
      b = next
    end do
  end function oracle

end program fortran_contract
