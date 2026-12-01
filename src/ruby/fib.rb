# frozen_string_literal: true

# Iterative Fibonacci with explicit decimal-digit arithmetic for CRuby, run as
# the interpreter, with --yjit or with --zjit from this same file.
#
# Numbers live in three rotating binary Strings, one byte per decimal digit,
# least significant first, starting at 32 digits and doubling as needed.
# Ruby's arbitrary-precision Integer is used only for the uint64 index, never
# for the Fibonacci values.
module FibDigits
  USAGE_ERROR = "Usage: fib INTEGER (non-negative)"
  INPUT_ERROR = "error: expected a non-negative integer"
  INDEX_ERROR = "error: integer index is too large"
  MEMORY_ERROR = "error: could not allocate memory"
  OUTPUT_ERROR = "error: could not write output"
  UINT64_MAX = 2**64 - 1

  # A diagnostic for stderr; the message is printed as is.
  class Failure < StandardError; end

  # Raised when a non-growing state runs out of preallocated capacity.
  class CapacityError < StandardError; end

  # Parses a decimal uint64 character by character, like the other CLIs:
  # the first invalid character or the first digit past uint64 decides.
  def self.parse_index(text)
    raise Failure, INPUT_ERROR if text.empty?

    index = 0
    text.each_byte do |byte|
      raise Failure, INPUT_ERROR unless byte >= 48 && byte <= 57

      index = index * 10 + (byte - 48)
      raise Failure, INDEX_ERROR if index > UINT64_MAX
    end
    index
  end

  def self.zeros(count)
    ("\0" * count).b
  end

  # Reusable digit state shared by the CLI, the warmed-kernel worker and tests.
  class DigitState
    attr_reader :capacity, :buffer_growths, :a_length

    def initialize(capacity, grow: true)
      @capacity = capacity
      @grow = grow
      @buffer_growths = 0
      @a = FibDigits.zeros(capacity)
      @b = FibDigits.zeros(capacity)
      @sum = FibDigits.zeros(capacity)
      reset
    end

    def reset
      zero = FibDigits.zeros(@capacity)
      @a.replace(zero)
      @b.replace(zero)
      @sum.replace(zero)
      @b.setbyte(0, 1)
      @a_length = 1
      @b_length = 1
    end

    # Performs `count` additions: A, B = B, A + B. The loop body is a block,
    # run once per addition: YJIT and ZJIT compile code only after it has been
    # called several times, so a plain `while` loop inside this method (called
    # once) would never be compiled. A block was faster under both JITs than
    # a separate digit method (see docs/TUNING.md).
    def run(count)
      a = @a
      b = @b
      sum = @sum
      a_length = @a_length
      b_length = @b_length
      count.times do
        length = a_length > b_length ? a_length : b_length
        if length >= @capacity
          raise CapacityError, "insufficient digit buffer capacity" unless @grow

          extra = FibDigits.zeros(@capacity)
          a << extra
          b << extra
          sum << extra
          @capacity *= 2
          @buffer_growths += 1
        end
        carry = 0
        i = 0
        while i < length
          value = carry
          value += a.getbyte(i) if i < a_length
          value += b.getbyte(i) if i < b_length
          carry = value >= 10 ? 1 : 0
          sum.setbyte(i, value - 10 * carry)
          i += 1
        end
        if carry != 0
          sum.setbyte(length, 1)
          length += 1
        end
        a, b, sum = b, sum, a
        a_length = b_length
        b_length = length
      end
      @a = a
      @b = b
      @sum = sum
      @a_length = a_length
      @b_length = b_length
    end

    # A as decimal text, most significant digit first.
    def text
      out = String.new(capacity: @a_length + 1, encoding: Encoding::BINARY)
      i = @a_length - 1
      while i >= 0
        out << (48 + @a.getbyte(i))
        i -= 1
      end
      out
    end
  end

  def self.main(argv)
    raise Failure, USAGE_ERROR unless argv.length == 1

    state = DigitState.new(32)
    state.run(parse_index(argv[0]))
    output = state.text << "\n"
    begin
      # Unbuffered, so a failed write raises here, not later at exit.
      $stdout.binmode
      $stdout.sync = true
      $stdout.write(output)
    rescue SystemCallError, IOError
      raise Failure, OUTPUT_ERROR
    end
    0
  rescue Failure => e
    report(e.message)
  rescue NoMemoryError, CapacityError
    report(MEMORY_ERROR)
  end

  def self.report(message)
    begin
      $stderr.write(message, "\n")
    rescue SystemCallError, IOError
      nil
    end
    1
  end
end

if $PROGRAM_NAME == __FILE__
  begin
    exit(FibDigits.main(ARGV))
  rescue Interrupt
    exit(130)
  end
end
