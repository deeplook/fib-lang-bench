-- Iterative Fibonacci with explicit decimal-digit arithmetic, for PUC Lua
-- (5.1+) and LuaJIT from the same source.
--
-- Numbers live in three rotating tables of decimal digits, least significant
-- first (index 1), starting at 32 digits and doubling as needed. Standard Lua
-- has no byte array, so each digit is a Lua number in a table slot.
--
-- Only Lua 5.1 syntax is used, so LuaJIT can parse the file. The uint64 index
-- is kept as two 32-bit halves: LuaJIT numbers are doubles, exact only up to
-- 2^53, while every value here stays below 2^36.

local USAGE_ERROR = "Usage: fib INTEGER (non-negative)"
local INPUT_ERROR = "error: expected a non-negative integer"
local INDEX_ERROR = "error: integer index is too large"
local MEMORY_ERROR = "error: could not allocate memory"
local OUTPUT_ERROR = "error: could not write output"
local UINT64_MAX = "18446744073709551615"
local TWO_32 = 4294967296

local floor = math.floor

local M = {}

-- Parses a decimal uint64 into (hi, lo) 32-bit halves. Errors are raised as
-- tables {message = ...}, checked character by character like the other CLIs:
-- the first invalid character or the first digit past uint64 decides.
function M.parse_index(text)
  if text == "" then error({message = INPUT_ERROR}, 0) end
  local significant = ""
  local hi, lo = 0, 0
  for position = 1, #text do
    local byte = text:byte(position)
    if byte < 48 or byte > 57 then error({message = INPUT_ERROR}, 0) end
    local digit = byte - 48
    if significant ~= "" or digit ~= 0 then
      significant = significant .. string.char(byte)
      if #significant > 20 or (#significant == 20 and significant > UINT64_MAX) then
        error({message = INDEX_ERROR}, 0)
      end
    end
    lo = lo * 10 + digit
    local carry = floor(lo / TWO_32)
    lo = lo - carry * TWO_32
    hi = hi * 10 + carry
  end
  return hi, lo
end

local function zeros(capacity)
  local t = {}
  for i = 1, capacity do t[i] = 0 end
  return t
end

-- Reusable digit state shared by the CLI and the warmed-kernel worker.
function M.new(capacity, grow)
  local state = {capacity = capacity, grow = grow, buffer_growths = 0,
                 a = zeros(capacity), b = zeros(capacity), sum = zeros(capacity)}
  M.reset(state)
  return state
end

function M.reset(state)
  local a, b, sum = state.a, state.b, state.sum
  for i = 1, state.capacity do a[i] = 0; b[i] = 0; sum[i] = 0 end
  b[1] = 1
  state.a_length, state.b_length = 1, 1
end

-- Performs `count` additions: A, B = B, A + B.
function M.run(state, count)
  local a, b, sum = state.a, state.b, state.sum
  local a_length, b_length = state.a_length, state.b_length
  local capacity = state.capacity
  for _ = 1, count do
    local length = a_length > b_length and a_length or b_length
    if length >= capacity then
      if not state.grow then error({message = "insufficient digit buffer capacity"}, 0) end
      local grown = capacity * 2
      for i = capacity + 1, grown do a[i] = 0; b[i] = 0; sum[i] = 0 end
      capacity = grown
      state.buffer_growths = state.buffer_growths + 1
    end
    local carry = 0
    for i = 1, length do
      local value = carry
      if i <= a_length then value = value + a[i] end
      if i <= b_length then value = value + b[i] end
      if value >= 10 then
        sum[i] = value - 10
        carry = 1
      else
        sum[i] = value
        carry = 0
      end
    end
    if carry ~= 0 then
      sum[length + 1] = 1
      length = length + 1
    end
    a, b, sum = b, sum, a
    a_length, b_length = b_length, length
  end
  state.a, state.b, state.sum = a, b, sum
  state.a_length, state.b_length = a_length, b_length
  state.capacity = capacity
end

-- A as decimal text, most significant digit first.
function M.text(state)
  local a, length = state.a, state.a_length
  local out = {}
  for i = 1, length do out[i] = a[length - i + 1] end
  return table.concat(out)
end

function M.fibonacci(hi, lo)
  local state = M.new(32, true)
  M.run(state, lo)
  for _ = 1, hi do M.run(state, TWO_32) end
  return M.text(state)
end

local function main(...)
  local ok, result = pcall(function(...)
    if select("#", ...) ~= 1 then error({message = USAGE_ERROR}, 0) end
    local text = M.fibonacci(M.parse_index((...))) .. "\n"
    if not io.stdout:write(text) or not io.stdout:flush() then
      error({message = OUTPUT_ERROR}, 0)
    end
  end, ...)
  if ok then return 0 end
  local message
  if type(result) == "table" then
    message = result.message
  elseif tostring(result):find("not enough memory", 1, true) then
    message = MEMORY_ERROR
  else
    error(result, 0)
  end
  io.stderr:write(message, "\n")
  return 1
end

if rawget(_G, "FIB_LIBRARY") then return M end
os.exit(main(...))
