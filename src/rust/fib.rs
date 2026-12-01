// Safe Rust counterpart to fib.s/fib.c; no crates, FFI, or unsafe code.
// Same iterative base-10 digit algorithm and 32-byte doubling buffer policy.
use std::io::{self, Write};
use std::os::fd::AsFd;
use std::os::unix::ffi::OsStrExt;

const USAGE: &str = "Usage: fib INTEGER (non-negative)";
const INPUT_ERROR: &str = "error: expected a non-negative integer";
const INDEX_ERROR: &str = "error: integer index is too large";
const MEMORY_ERROR: &str = "error: could not allocate memory";
const OUTPUT_ERROR: &str = "error: could not write output";

fn parse_index(input: &[u8]) -> Result<u64, &'static str> {
    if input.is_empty() {
        return Err(INPUT_ERROR);
    }
    let mut n = 0_u64;
    for &byte in input {
        if !byte.is_ascii_digit() {
            return Err(INPUT_ERROR);
        }
        n = n
            .checked_mul(10)
            .and_then(|value| value.checked_add(u64::from(byte - b'0')))
            .ok_or(INDEX_ERROR)?;
    }
    Ok(n)
}

// Initialize accessible bytes once per growth; indexing stays bounds-checked.
// Fallible reservation avoids aborting on digit-buffer allocation failure.
fn grow_buffer(buffer: &mut Vec<u8>, length: usize) -> Result<(), &'static str> {
    if length > buffer.len() {
        buffer
            .try_reserve_exact(length - buffer.len())
            .map_err(|_| MEMORY_ERROR)?;
        buffer.resize(length, 0);
    }
    Ok(())
}

fn fibonacci(mut remaining: u64) -> Result<Vec<u8>, &'static str> {
    let mut capacity = 32_usize;
    let (mut a, mut b, mut sum) = (Vec::new(), Vec::new(), Vec::new());
    grow_buffer(&mut a, capacity)?;
    grow_buffer(&mut b, capacity)?;
    grow_buffer(&mut sum, capacity)?;
    b[0] = 1;
    let (mut a_length, mut b_length) = (1, 1);

    // At step k: a=F(k), b=F(k+1), with little-endian decimal digits.
    while remaining != 0 {
        let mut length = a_length.max(b_length);
        if length == capacity {
            capacity = capacity.checked_mul(2).ok_or(MEMORY_ERROR)?;
            grow_buffer(&mut a, capacity)?;
            grow_buffer(&mut b, capacity)?;
            grow_buffer(&mut sum, capacity)?;
        }
        // Sum in u32 like C's `unsigned`: a u8 sum adds a wrap-around mask
        // to the loop-carried carry chain and costs ~20% (see docs/TUNING.md).
        let mut carry = 0_u32;
        for i in 0..length {
            let value = carry
                + if i < a_length { u32::from(a[i]) } else { 0 }
                + if i < b_length { u32::from(b[i]) } else { 0 };
            carry = u32::from(value >= 10);
            sum[i] = (value - if carry != 0 { 10 } else { 0 }) as u8;
        }
        if carry != 0 {
            sum[length] = 1;
            length += 1;
        }
        std::mem::swap(&mut a, &mut b);
        std::mem::swap(&mut b, &mut sum);
        a_length = b_length;
        b_length = length;
        remaining -= 1;
    }

    let mut output = Vec::new();
    grow_buffer(&mut output, a_length.checked_add(1).ok_or(MEMORY_ERROR)?)?;
    for i in 0..a_length {
        output[i] = a[a_length - i - 1] + b'0';
    }
    output[a_length] = b'\n';
    Ok(output)
}

fn emit(writer: &mut impl Write, output: &[u8]) -> io::Result<()> {
    writer.write_all(output)
}

fn run() -> Result<(), &'static str> {
    let mut args = std::env::args_os().skip(1);
    let arg = args.next().ok_or(USAGE)?;
    if args.next().is_some() {
        return Err(USAGE);
    }
    let output = fibonacci(parse_index(arg.as_os_str().as_bytes())?)?;
    // Write through a File so EBADF is reported rather than suppressed by Stdout.
    let descriptor = io::stdout()
        .as_fd()
        .try_clone_to_owned()
        .map_err(|_| OUTPUT_ERROR)?;
    let mut stdout = std::fs::File::from(descriptor);
    emit(&mut stdout, &output).map_err(|_| OUTPUT_ERROR)?;
    stdout.flush().map_err(|_| OUTPUT_ERROR)
}

fn main() -> std::process::ExitCode {
    match run() {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(message) => {
            let _ = writeln!(io::stderr().lock(), "{message}");
            std::process::ExitCode::FAILURE
        }
    }
}
