! Arithmetic-only worker using src/fortran/fib_digits.f90's production kernel.
! Usage (see PROTOCOL.md):
!   fortran_worker INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE
! Clock: system_clock with int64 counts (monotonic; the rate is reported).
program fortran_worker
  use, intrinsic :: iso_fortran_env, only: int64
  use fib_digits
  implicit none
  type(digit_state) :: state
  character(len=:), allocatable :: expected, result, json
  character(len=32) :: field
  integer(int64) :: n, capacity, runs, warmups, iteration, start, finish, rate, verified
  integer(int64), allocatable :: samples(:)
  integer :: status, i

  if (command_argument_count() /= 5) call fail('expected INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE')
  n = integer_argument(1)
  capacity = integer_argument(2)
  runs = integer_argument(3)
  warmups = integer_argument(4)
  if (n < 0 .or. capacity < 32 .or. popcnt(capacity) /= 1 .or. runs <= 0 .or. warmups < 0) &
    call fail('invalid parameters')
  call read_oracle(expected)

  call state_init(state, capacity, .false., status)
  if (status /= OK) call fail('could not allocate buffers')
  allocate(samples(runs))
  verified = 0
  result = ''
  call system_clock(count_rate=rate)
  do iteration = 1, warmups + runs
    call state_reset(state)
    call system_clock(start)
    call state_run(state, n, status)
    call system_clock(finish)
    if (status == ERROR_CAPACITY) call fail('insufficient digit buffer capacity')
    if (status /= OK) call fail('kernel failed')
    call state_text(state, result, status)
    if (status /= OK .or. result /= expected) call fail('oracle mismatch')
    verified = verified + 1
    if (iteration > warmups) samples(iteration - warmups) = (finish - start) * (1000000000_int64 / rate)
  end do
  if (state%buffer_growths /= 0) call fail('buffer grew')

  json = '{"samples_ns":['
  do i = 1, size(samples)
    write(field, '(i0)') samples(i)
    if (i > 1) json = json // ','
    json = json // trim(field)
  end do
  write(field, '(i0)') capacity
  json = json // '],"result":"' // result // '","capacity":' // trim(field)
  write(field, '(i0)') verified
  json = json // ',"verified_iterations":' // trim(field) // ',"buffer_growths":0'
  write(field, '(i0)') rate
  json = json // ',"clock":"system_clock (int64, ' // trim(field) // ' counts/s)"}' // achar(10)
  if (.not. write_all(1, json)) call fail('could not write output')

contains

  integer(int64) function integer_argument(position)
    integer, intent(in) :: position
    character(len=32) :: text
    integer :: length, status

    call get_command_argument(position, text, length=length, status=status)
    if (status /= 0 .or. length == 0 .or. length > len(text)) call fail('invalid parameters')
    read(text, *, iostat=status) integer_argument
    if (status /= 0 .or. verify(trim(text), '-0123456789') /= 0) call fail('invalid parameters')
  end function integer_argument

  subroutine read_oracle(text)
    character(len=:), allocatable, intent(out) :: text
    character(len=:), allocatable :: path
    integer :: length, unit, status
    integer(int64) :: size_bytes

    call get_command_argument(5, length=length)
    allocate(character(len=length) :: path)
    call get_command_argument(5, path)
    open(newunit=unit, file=path, access='stream', form='unformatted', status='old', &
         action='read', iostat=status)
    if (status /= 0) call fail('cannot read oracle')
    inquire(unit=unit, size=size_bytes)
    if (size_bytes <= 0) call fail('invalid oracle')
    allocate(character(len=size_bytes) :: text)
    read(unit, iostat=status) text
    close(unit)
    if (status /= 0 .or. verify(text, '0123456789') /= 0) call fail('invalid oracle')
  end subroutine read_oracle

  subroutine fail(message)
    character(len=*), intent(in) :: message
    logical :: ignored

    ignored = write_all(2, 'error: ' // message // achar(10))
    stop 1, quiet=.true.
  end subroutine fail

end program fortran_worker
