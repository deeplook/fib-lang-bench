include!("../src/wasm/fib_wasm.rs");

#[test]
fn initialized_growth_and_failure() {
    let mut bytes = vec![7];
    grow_buffer(&mut bytes, 32).unwrap();
    assert_eq!(bytes[0], 7);
    assert!(bytes[1..].iter().all(|&b| b == 0));
    grow_buffer(&mut bytes, 16).unwrap();
    assert_eq!(bytes.len(), 32);
    assert!(grow_buffer(&mut bytes, usize::MAX).is_err());
}

#[test]
fn arithmetic_base_carry_and_growth() {
    for (n, expected) in [
        (0, "0\n"),
        (1, "1\n"),
        (2, "1\n"),
        (7, "13\n"),
        (100, "354224848179261915075\n"),
        (200, "280571172992510140037611932413038677189525\n"),
    ] {
        assert_eq!(compute(n).unwrap(), expected.as_bytes());
    }
}

#[test]
fn abi_repeated_calls_and_failure_clear_output() {
    assert_eq!(fibonacci(100), 0);
    assert_eq!(result_len(), 22);
    assert_ne!(result_ptr(), 0);
    assert_eq!(fibonacci(0), 0);
    OUTPUT.with(|o| assert_eq!(&*o.borrow(), b"0\n"));
    assert_eq!(publish(|| Err(MEMORY_ERROR)), 1);
    assert_eq!(result_len(), 0);
    assert_eq!(fibonacci(7), 0);
    OUTPUT.with(|o| assert_eq!(&*o.borrow(), b"13\n"));
}
