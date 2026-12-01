// Standalone safe Rust WebAssembly module; decimal digits, no bigint arithmetic.
use std::cell::RefCell;
use std::cell::Cell;

const MEMORY_ERROR: &str = "error: could not allocate memory";
thread_local! {
    static OUTPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
    static DIGITS: RefCell<[Vec<u8>; 3]> = const { RefCell::new([Vec::new(), Vec::new(), Vec::new()]) };
    static LENGTHS: Cell<[usize; 3]> = const { Cell::new([1, 1, 0]) };
    static CAPACITY: Cell<usize> = const { Cell::new(0) };
}

#[no_mangle]
pub extern "C" fn prepare(capacity: usize) -> u32 {
    if capacity < 32 || !capacity.is_power_of_two() { return 1; }
    DIGITS.with(|d| { let mut d=d.borrow_mut(); for b in d.iter_mut() { b.clear(); if b.try_reserve_exact(capacity).is_err() { return; } b.resize(capacity,0); } });
    let ok = DIGITS.with(|d| d.borrow().iter().all(|b| b.len() == capacity));
    if !ok { return 1; }
    CAPACITY.with(|c| c.set(capacity));
    reset()
}

#[no_mangle]
pub extern "C" fn reset() -> u32 {
    let cap=CAPACITY.with(Cell::get); if cap < 32 { return 1; }
    DIGITS.with(|d| { let mut d=d.borrow_mut(); for b in d.iter_mut() { b.fill(0); } d[1][0]=1; });
    LENGTHS.with(|l| l.set([1,1,0])); 0
}

#[no_mangle]
pub extern "C" fn run(n:u64)->u32 {
    let cap=CAPACITY.with(Cell::get); if cap < 32 { return 1; }
    DIGITS.with(|d| LENGTHS.with(|lens| {
        let mut d=d.borrow_mut(); let mut x=lens.get();
        for _ in 0..n {
            let (a,b)=(x[0],x[1]); let mut len=x[0].max(x[1]);
            if len >= cap { lens.set([0,0,0]); return 1; }
            // Sum and carry in u32 like C's `unsigned`: a u8 sum adds a wrap-around
            // mask to the loop-carried carry chain (see docs/TUNING.md).
            let mut carry=0u32;
            for i in 0..len { let v=carry+(if i<a {u32::from(d[0][i])}else{0})+(if i<b {u32::from(d[1][i])}else{0}); carry=u32::from(v>=10); d[2][i]=(v-if carry>0{10}else{0}) as u8; }
            if carry>0 { if len>=cap{return 1} d[2][len]=1;len+=1; }
            d.swap(0,1);d.swap(1,2); x=[x[1],len,x[0]];
        }
        lens.set(x);0
    }))
}

#[no_mangle] pub extern "C" fn digits_ptr()->usize { DIGITS.with(|d| d.borrow()[0].as_ptr() as usize) }
#[no_mangle] pub extern "C" fn digits_len()->usize { LENGTHS.with(|l| l.get()[0]) }

fn grow_buffer(buffer: &mut Vec<u8>, length: usize) -> Result<(), &'static str> {
    if length > buffer.len() {
        buffer
            .try_reserve_exact(length - buffer.len())
            .map_err(|_| MEMORY_ERROR)?;
        buffer.resize(length, 0);
    }
    Ok(())
}

fn compute(mut remaining: u64) -> Result<Vec<u8>, &'static str> {
    let mut capacity = 32_usize;
    let (mut a, mut b, mut sum) = (Vec::new(), Vec::new(), Vec::new());
    grow_buffer(&mut a, capacity)?;
    grow_buffer(&mut b, capacity)?;
    grow_buffer(&mut sum, capacity)?;
    b[0] = 1;
    let (mut a_length, mut b_length) = (1, 1);
    while remaining != 0 {
        let mut length = a_length.max(b_length);
        if length == capacity {
            capacity = capacity.checked_mul(2).ok_or(MEMORY_ERROR)?;
            grow_buffer(&mut a, capacity)?;
            grow_buffer(&mut b, capacity)?;
            grow_buffer(&mut sum, capacity)?;
        }
        // Sum in u32 like C's `unsigned` (a u8 sum lengthens the carry chain).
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

// Clear the previous result before any fallible computation; no stale result on failure.
fn publish(compute: impl FnOnce() -> Result<Vec<u8>, &'static str>) -> u32 {
    OUTPUT.with(|output| *output.borrow_mut() = Vec::new());
    match compute() {
        Ok(bytes) => {
            OUTPUT.with(|output| *output.borrow_mut() = bytes);
            0
        }
        Err(_) => 1,
    }
}

#[no_mangle]
pub extern "C" fn fibonacci(n: u64) -> u32 {
    publish(|| compute(n))
}

// Module-owned bytes are valid only until the next fibonacci call.
#[no_mangle]
pub extern "C" fn result_ptr() -> usize {
    OUTPUT.with(|output| output.borrow().as_ptr() as usize)
}

#[no_mangle]
pub extern "C" fn result_len() -> usize {
    OUTPUT.with(|output| output.borrow().len())
}
