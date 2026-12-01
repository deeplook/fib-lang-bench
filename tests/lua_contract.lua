-- Internal checks for src/lua/fib.lua, run under each Lua runtime by
-- tests/test_lua_contract.py. Prints "ok" on success; errors otherwise.
local root = (arg and arg[0] or ""):match("^(.*)/tests/[^/]*$") or "."
FIB_LIBRARY = true
local fib = dofile(root .. "/src/lua/fib.lua")

local function check(condition, message)
  if not condition then error(message, 2) end
end

local function oracle(n)
  -- Independent decimal-string addition, most significant digit first.
  local a, b = "0", "1"
  for _ = 1, n do
    local out, carry, i, j = {}, 0, #a, #b
    while i > 0 or j > 0 or carry > 0 do
      local s = carry + (i > 0 and a:byte(i) - 48 or 0) + (j > 0 and b:byte(j) - 48 or 0)
      out[#out + 1] = s % 10
      carry = s >= 10 and 1 or 0
      i, j = i - 1, j - 1
    end
    local text = {}
    for k = #out, 1, -1 do text[#text + 1] = out[k] end
    a, b = b, table.concat(text)
  end
  return a
end

-- uint64 parsing into 32-bit halves.
local cases = {
  {"0", 0, 0}, {"000", 0, 0}, {"4294967295", 0, 4294967295}, {"4294967296", 1, 0},
  {"18446744073709551615", 4294967295, 4294967295},
  {"0018446744073709551615", 4294967295, 4294967295},
}
for _, case in ipairs(cases) do
  local hi, lo = fib.parse_index(case[1])
  check(hi == case[2] and lo == case[3], "parse_index " .. case[1])
end
for _, text in ipairs({"18446744073709551616", "99999999999999999999x"}) do
  local ok, err = pcall(fib.parse_index, text)
  check(not ok and err.message == "error: integer index is too large", "overflow " .. text)
end
local ok, err = pcall(fib.parse_index, "12x")
check(not ok and err.message == "error: expected a non-negative integer", "invalid 12x")

-- Growth: 32 digits double until F(n+1) fits.
for _, n in ipairs({0, 1, 2, 10, 150, 151, 300, 1000}) do
  local state = fib.new(32, true)
  fib.run(state, n)
  check(fib.text(state) == oracle(n), "value " .. n)
end
local state = fib.new(32, true)
fib.run(state, 1000)
check(state.capacity == 256 and state.buffer_growths == 3, "growth count")

-- Preallocated reuse without growth, and the capacity error.
local fixed = fib.new(4096, false)
for _, n in ipairs({1000, 0, 1, 2, 10}) do
  fib.reset(fixed)
  fib.run(fixed, n)
  check(fib.text(fixed) == oracle(n), "reuse " .. n)
  check(fixed.capacity == 4096 and fixed.buffer_growths == 0, "no growth " .. n)
end
local tiny = fib.new(32, false)
local tiny_ok, tiny_err = pcall(fib.run, tiny, 1000)
check(not tiny_ok and tiny_err.message == "insufficient digit buffer capacity", "capacity error")

-- Running in two halves equals running once (the hi/lo counter path).
local split = fib.new(32, true)
fib.run(split, 600)
fib.run(split, 400)
check(fib.text(split) == oracle(1000), "split run")

print("ok")
