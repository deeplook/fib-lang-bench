! Fortran counterpart to fib.c: the CLI around the fib_digits module
! (fib_digits.f90). Same iterative algorithm and representation; no
! big-integer library.

program fib
  use, intrinsic :: iso_fortran_env, only: int64
  use fib_digits
  implicit none
  type(digit_state) :: state
  character(len=:), allocatable :: argument, text
  integer(int64) :: hi, lo, block
  integer :: length, status

  if (command_argument_count() /= 1) call fail('Usage: fib INTEGER (non-negative)')
  call get_command_argument(1, length=length)
  allocate(character(len=length) :: argument)
  if (length > 0) call get_command_argument(1, argument)

  call parse_index(argument, hi, lo, status)
  if (status == ERROR_INPUT) call fail('error: expected a non-negative integer')
  if (status == ERROR_INDEX) call fail('error: integer index is too large')

  call state_init(state, 32_int64, .true., status)
  if (status == OK) call state_run(state, lo, status)
  do block = 1, hi
    if (status /= OK) exit
    call state_run(state, TWO_32, status)
  end do
  if (status == OK) call state_text(state, text, status)
  if (status /= OK) call fail('error: could not allocate memory')
  if (.not. write_all(1, text // achar(10))) call fail('error: could not write output')

contains

  subroutine fail(message)
    character(len=*), intent(in) :: message
    logical :: ignored

    ignored = write_all(2, message // achar(10))
    stop 1, quiet=.true.
  end subroutine fail

end program fib
