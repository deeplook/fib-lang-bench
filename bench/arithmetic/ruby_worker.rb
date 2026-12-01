# frozen_string_literal: true

# Arithmetic-only worker using src/ruby/fib.rb's production digit kernel.
# Run with plain `ruby`, `ruby --yjit` or `ruby --zjit`. Usage (PROTOCOL.md):
#   ruby ruby_worker.rb INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE
# Clock: Process.clock_gettime(Process::CLOCK_MONOTONIC, :nanosecond).
require_relative "../../src/ruby/fib"

def fail(message)
  warn("error: #{message}")
  exit(1)
end

fail("expected INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE") unless ARGV.length == 5
n, capacity, runs, warmups = ARGV[0, 4].map do |text|
  fail("invalid parameters") unless text.match?(/\A-?\d+\z/)
  Integer(text, 10)
end
if n.negative? || capacity < 32 || (capacity & (capacity - 1)) != 0 || runs <= 0 || warmups.negative?
  fail("invalid parameters")
end
expected = begin
  File.binread(ARGV[4])
rescue SystemCallError
  fail("cannot read oracle")
end
fail("invalid oracle") if expected.empty? || !expected.match?(/\A[0-9]+\z/)

state = FibDigits::DigitState.new(capacity, grow: false)
samples = []
verified = 0
result = ""
(warmups + runs).times do |iteration|
  state.reset
  start = Process.clock_gettime(Process::CLOCK_MONOTONIC, :nanosecond)
  begin
    state.run(n)
  rescue FibDigits::CapacityError => e
    fail(e.message)
  end
  elapsed = Process.clock_gettime(Process::CLOCK_MONOTONIC, :nanosecond) - start
  result = state.text
  fail("oracle mismatch") unless result == expected
  verified += 1
  samples << elapsed if iteration >= warmups
end
fail("buffer grew") unless state.buffer_growths.zero?

puts(%({"samples_ns":[#{samples.join(',')}],"result":"#{result}","capacity":#{capacity},) +
     %("verified_iterations":#{verified},"buffer_growths":0,) +
     %("clock":"Process.clock_gettime(CLOCK_MONOTONIC, :nanosecond)"}))
