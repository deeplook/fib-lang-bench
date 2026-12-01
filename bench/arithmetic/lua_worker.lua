-- Arithmetic-only worker using src/lua/fib.lua's production digit kernel.
-- Runs unchanged on PUC Lua and LuaJIT. Usage (see PROTOCOL.md):
--   lua lua_worker.lua INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE
--
-- Clock: os.clock (process CPU time), the only sub-second clock standard Lua
-- has. The kernel is single-threaded and CPU-bound, so CPU time tracks wall
-- time; the same clock is used on both runtimes.

local function fail(message)
  io.stderr:write("error: ", message, "\n")
  os.exit(1)
end

local script_dir = (arg and arg[0] or ""):match("^(.*)/[^/]*$") or "."
FIB_LIBRARY = true
local fib = dofile(script_dir .. "/../../src/lua/fib.lua")

local function integer(text)
  if text == nil or not text:match("^%-?%d+$") then fail("invalid parameters") end
  return tonumber(text)
end

local function main(...)
  if select("#", ...) ~= 5 then
    fail("expected INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE")
  end
  local args = {...}
  local n, capacity, runs, warmups = integer(args[1]), integer(args[2]), integer(args[3]), integer(args[4])
  local power = capacity
  while power > 1 and power % 2 == 0 do power = power / 2 end
  if n < 0 or capacity < 32 or power ~= 1 or runs <= 0 or warmups < 0 then
    fail("invalid parameters")
  end
  local file = io.open(args[5], "rb")
  if not file then fail("cannot read oracle") end
  local expected = file:read("*a")
  file:close()
  if expected == "" or expected:find("[^0-9]") then fail("invalid oracle") end

  local state = fib.new(capacity, false)
  local samples, verified, result = {}, 0, ""
  for iteration = 1, warmups + runs do
    fib.reset(state)
    local start = os.clock()
    local ok, err = pcall(fib.run, state, n)
    local elapsed = os.clock() - start
    if not ok then fail(type(err) == "table" and err.message or tostring(err)) end
    result = fib.text(state)
    if result ~= expected then fail("oracle mismatch") end
    verified = verified + 1
    if iteration > warmups then
      samples[#samples + 1] = string.format("%.0f", elapsed * 1e9)
    end
  end
  if state.buffer_growths ~= 0 then fail("buffer grew") end
  io.stdout:write('{"samples_ns":[', table.concat(samples, ","), '],"result":"', result,
                  '","capacity":', string.format("%d", capacity),
                  ',"verified_iterations":', string.format("%d", verified),
                  ',"buffer_growths":0,"clock":"os.clock (process CPU time)"}\n')
end

main(...)
