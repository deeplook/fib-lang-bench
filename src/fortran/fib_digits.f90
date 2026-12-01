! Digit kernel shared by the Fortran CLI (fib.f90), its warmed-kernel worker
! and its tests: little-endian base-10 digits, one byte (integer(int8)) per
! digit, three rotating buffers, 32-digit initial capacity, doubling growth.
!
! The uint64 index is kept as two 32-bit halves in int64 variables: standard
! Fortran has no unsigned integers. Output goes through libc write(2), because
! gfortran's own I/O does not report failed writes to stdout.

module fib_digits
  use, intrinsic :: iso_c_binding, only: c_char, c_int, c_long, c_ptr, c_size_t, c_f_pointer
  use, intrinsic :: iso_fortran_env, only: int8, int32, int64
  implicit none
  private

  public :: digit_state, parse_index, state_init, state_reset, state_run, state_text, write_all
  public :: OK, ERROR_INPUT, ERROR_INDEX, ERROR_MEMORY, ERROR_CAPACITY, TWO_32

  integer, parameter :: OK = 0, ERROR_INPUT = 1, ERROR_INDEX = 2, ERROR_MEMORY = 3, &
                        ERROR_CAPACITY = 4
  integer(int64), parameter :: TWO_32 = 4294967296_int64
  character(len=*), parameter :: UINT64_MAX = '18446744073709551615'
  integer(c_int), parameter :: EINTR = 4

  type :: digit_state
    integer(int8), allocatable :: a(:), b(:), sum(:)
    integer(int64) :: capacity = 0, a_length = 1, b_length = 1, buffer_growths = 0
    logical :: grow = .true.
  end type digit_state

  interface
    function c_write(fd, buffer, count) bind(C, name='write') result(written)
      import :: c_char, c_int, c_long, c_size_t
      integer(c_int), value :: fd
      character(kind=c_char), intent(in) :: buffer(*)
      integer(c_size_t), value :: count
      integer(c_long) :: written
    end function c_write

    function c_errno_location() bind(C, name='__error') result(location)
      import :: c_ptr
      type(c_ptr) :: location
    end function c_errno_location
  end interface

contains

  ! Parses a decimal uint64 into (hi, lo) 32-bit halves, character by
  ! character like the other CLIs: the first invalid character or the first
  ! digit past uint64 decides the error.
  subroutine parse_index(text, hi, lo, status)
    character(len=*), intent(in) :: text
    integer(int64), intent(out) :: hi, lo
    integer, intent(out) :: status
    character(len=20) :: significant
    integer :: count, position, digit
    integer(int64) :: carry

    hi = 0
    lo = 0
    count = 0
    significant = ''
    status = OK
    if (len(text) == 0) then
      status = ERROR_INPUT
      return
    end if
    do position = 1, len(text)
      digit = ichar(text(position:position)) - ichar('0')
      if (digit < 0 .or. digit > 9) then
        status = ERROR_INPUT
        return
      end if
      if (count > 0 .or. digit /= 0) then
        count = count + 1
        if (count > 20) then
          status = ERROR_INDEX
          return
        end if
        significant(count:count) = text(position:position)
        if (count == 20 .and. significant > UINT64_MAX) then
          status = ERROR_INDEX
          return
        end if
      end if
      lo = lo * 10 + digit
      carry = lo / TWO_32
      lo = lo - carry * TWO_32
      hi = hi * 10 + carry
    end do
  end subroutine parse_index

  subroutine state_init(state, capacity, grow, status)
    type(digit_state), intent(inout) :: state
    integer(int64), intent(in) :: capacity
    logical, intent(in) :: grow
    integer, intent(out) :: status
    integer :: allocation

    status = OK
    if (allocated(state%a)) deallocate(state%a)
    if (allocated(state%b)) deallocate(state%b)
    if (allocated(state%sum)) deallocate(state%sum)
    allocate(state%a(capacity), state%b(capacity), state%sum(capacity), stat=allocation)
    if (allocation /= 0) then
      status = ERROR_MEMORY
      return
    end if
    state%capacity = capacity
    state%grow = grow
    state%buffer_growths = 0
    call state_reset(state)
  end subroutine state_init

  subroutine state_reset(state)
    type(digit_state), intent(inout) :: state

    state%a = 0_int8
    state%b = 0_int8
    state%sum = 0_int8
    state%b(1) = 1_int8
    state%a_length = 1
    state%b_length = 1
  end subroutine state_reset

  ! One addition, digit by digit: sum = a + b over `length` digits. Explicit-
  ! shape dummies tell the compiler the three buffers do not alias. The sum
  ! and carry are 32-bit, like C's `unsigned`: with int8, GCC sign-extends
  ! after each add and the kernel ran 1.42x slower (see docs/TUNING.md).
  subroutine add_digits(a, b, sum, a_length, b_length, length, carry)
    integer(int64), intent(in) :: a_length, b_length, length
    integer(int8), intent(in) :: a(length), b(length)
    integer(int8), intent(inout) :: sum(length)
    integer(int32), intent(out) :: carry
    integer(int32) :: value
    integer(int64) :: i

    carry = 0
    do i = 1, length
      value = carry
      if (i <= a_length) value = value + a(i)
      if (i <= b_length) value = value + b(i)
      carry = merge(1_int32, 0_int32, value >= 10)
      sum(i) = int(value - 10 * carry, int8)
    end do
  end subroutine add_digits

  subroutine grow_buffer(buffer, capacity, status)
    integer(int8), allocatable, intent(inout) :: buffer(:)
    integer(int64), intent(in) :: capacity
    integer, intent(out) :: status
    integer(int8), allocatable :: grown(:)
    integer :: allocation

    allocate(grown(capacity), stat=allocation)
    if (allocation /= 0) then
      status = ERROR_MEMORY
      return
    end if
    grown = 0_int8
    grown(1:size(buffer, kind=int64)) = buffer
    call move_alloc(grown, buffer)
    status = OK
  end subroutine grow_buffer

  ! Performs `count` additions: A, B = B, A + B.
  subroutine state_run(state, count, status)
    type(digit_state), intent(inout) :: state
    integer(int64), intent(in) :: count
    integer, intent(out) :: status
    integer(int8), allocatable :: old_a(:)
    integer(int64) :: step, length
    integer(int32) :: carry

    status = OK
    do step = 1, count
      length = max(state%a_length, state%b_length)
      if (length >= state%capacity) then
        if (.not. state%grow) then
          status = ERROR_CAPACITY
          return
        end if
        if (state%capacity > shiftr(huge(state%capacity), 1)) then
          status = ERROR_MEMORY
          return
        end if
        state%capacity = state%capacity * 2
        call grow_buffer(state%a, state%capacity, status)
        if (status == OK) call grow_buffer(state%b, state%capacity, status)
        if (status == OK) call grow_buffer(state%sum, state%capacity, status)
        if (status /= OK) return
        state%buffer_growths = state%buffer_growths + 1
      end if
      call add_digits(state%a, state%b, state%sum, state%a_length, state%b_length, length, carry)
      if (carry /= 0) then
        length = length + 1
        state%sum(length) = 1_int8
      end if
      call move_alloc(state%a, old_a)
      call move_alloc(state%b, state%a)
      call move_alloc(state%sum, state%b)
      call move_alloc(old_a, state%sum)
      state%a_length = state%b_length
      state%b_length = length
    end do
  end subroutine state_run

  ! A as decimal text, most significant digit first.
  subroutine state_text(state, text, status)
    type(digit_state), intent(in) :: state
    character(len=:), allocatable, intent(out) :: text
    integer, intent(out) :: status
    integer(int64) :: i
    integer :: allocation

    allocate(character(len=state%a_length) :: text, stat=allocation)
    if (allocation /= 0) then
      status = ERROR_MEMORY
      return
    end if
    do i = 1, state%a_length
      text(i:i) = achar(48 + state%a(state%a_length - i + 1))
    end do
    status = OK
  end subroutine state_text

  ! Writes all of `text` to a file descriptor with write(2), retrying on
  ! EINTR and continuing after partial writes. Returns .false. on failure.
  logical function write_all(fd, text)
    integer(c_int), intent(in) :: fd
    character(len=*), intent(in) :: text
    integer(int64) :: offset, total
    integer(c_long) :: written
    integer(c_int), pointer :: errno

    write_all = .false.
    total = len(text, kind=int64)
    offset = 1
    do while (offset <= total)
      written = c_write(fd, text(offset:), int(total - offset + 1, c_size_t))
      if (written < 0) then
        call c_f_pointer(c_errno_location(), errno)
        if (errno == EINTR) cycle
        return
      end if
      if (written == 0) return
      offset = offset + written
    end do
    write_all = .true.
  end function write_all

end module fib_digits

