# frozen_string_literal: true

# Internal checks for src/ruby/fib.rb, run under each Ruby mode (interpreter,
# --yjit, --zjit) by tests/test_native_contracts.py. Plain checks, no gems.
# Prints "RubyContract: N checks passed".
require_relative "../src/ruby/fib"

$checks = 0

def check(condition, label)
  abort("FAILED: #{label}") unless condition
  $checks += 1
end

# Independent decimal-string addition, most significant digit first.
def oracle(n)
  a = "0"
  b = "1"
  n.times do
    out = []
    carry = 0
    i = a.length - 1
    j = b.length - 1
    while i >= 0 || j >= 0 || carry > 0
      digit = carry + (i >= 0 ? a[i].ord - 48 : 0) + (j >= 0 ? b[j].ord - 48 : 0)
      out << (digit % 10)
      carry = digit / 10
      i -= 1
      j -= 1
    end
    a, b = b, out.reverse.join
  end
  a
end

def failure_message
  yield
  nil
rescue FibDigits::Failure => e
  e.message
end

# uint64 parsing.
{ "0" => 0, "000" => 0, "4294967296" => 2**32, "18446744073709551615" => 2**64 - 1,
  "0018446744073709551615" => 2**64 - 1 }.each do |text, value|
  check(FibDigits.parse_index(text) == value, "parse #{text}")
end
check(failure_message { FibDigits.parse_index("18446744073709551616") } == FibDigits::INDEX_ERROR, "overflow")
check(failure_message { FibDigits.parse_index("99999999999999999999x") } == FibDigits::INDEX_ERROR,
      "overflow before invalid character")
check(failure_message { FibDigits.parse_index("12x") } == FibDigits::INPUT_ERROR, "invalid character")
check(failure_message { FibDigits.parse_index("") } == FibDigits::INPUT_ERROR, "empty")

# Growing state: values and growth count.
[0, 1, 2, 10, 150, 151, 300, 1000].each do |n|
  state = FibDigits::DigitState.new(32)
  state.run(n)
  check(state.text == oracle(n), "value #{n}")
end
state = FibDigits::DigitState.new(32)
state.run(1000)
check(state.capacity == 256 && state.buffer_growths == 3, "growth count")

# Preallocated reuse without growth, and the capacity error.
fixed = FibDigits::DigitState.new(4096, grow: false)
[1000, 0, 1, 2, 10].each do |n|
  fixed.reset
  fixed.run(n)
  check(fixed.text == oracle(n), "reuse #{n}")
  check(fixed.capacity == 4096 && fixed.buffer_growths.zero?, "no growth #{n}")
end
tiny = FibDigits::DigitState.new(32, grow: false)
begin
  tiny.run(1000)
  check(false, "capacity error")
rescue FibDigits::CapacityError
  check(true, "capacity error")
end

# Running in two parts equals running once.
split = FibDigits::DigitState.new(32)
split.run(600)
split.run(400)
check(split.text == oracle(1000), "split run")

puts "RubyContract: #{$checks} checks passed"
