include!("../src/rust/fib.rs");

#[cfg(test)]
mod contracts {
    use super::*;

    #[test]
    fn parses_full_index_range_without_computing_it() {
        assert_eq!(parse_index(b"18446744073709551615"), Ok(u64::MAX));
        assert_eq!(parse_index(b"000100"), Ok(100));
        assert_eq!(parse_index(b"18446744073709551616"), Err(INDEX_ERROR));
        assert_eq!(parse_index(b"-1"), Err(INPUT_ERROR));
        assert_eq!(parse_index(b""), Err(INPUT_ERROR));
    }

    #[test]
    fn impossible_reservation_fails_without_losing_existing_data() {
        let mut data = vec![7, 8];
        assert_eq!(grow_buffer(&mut data, usize::MAX), Err(MEMORY_ERROR));
        assert_eq!(data, [7, 8]);
        grow_buffer(&mut data, 32).unwrap();
        assert_eq!(data.len(), 32);
        assert_eq!(&data[..2], &[7, 8]);
    }

    #[test]
    fn fibonacci_base_cases_and_carry_chain() {
        for (n, expected) in [
            (0, "0\n"),
            (1, "1\n"),
            (2, "1\n"),
            (100, "354224848179261915075\n"),
        ] {
            assert_eq!(fibonacci(n).unwrap(), expected.as_bytes());
        }
    }

    struct PartialWriter {
        calls: usize,
        output: Vec<u8>,
    }

    impl Write for PartialWriter {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            self.calls += 1;
            if self.calls % 5 == 1 {
                return Err(io::Error::from(io::ErrorKind::Interrupted));
            }
            let count = bytes.len().min(7);
            self.output.extend_from_slice(&bytes[..count]);
            Ok(count)
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    #[test]
    fn retries_partial_and_interrupted_output() {
        let expected = fibonacci(1000).unwrap();
        let mut writer = PartialWriter {
            calls: 0,
            output: Vec::new(),
        };
        emit(&mut writer, &expected).unwrap();
        assert_eq!(writer.output, expected);
        assert!(writer.calls > 1);
    }

    #[test]
    fn zero_length_output_fails_instead_of_looping() {
        let mut full = &mut [0_u8; 0][..];
        assert_eq!(
            emit(&mut full, b"123\n").unwrap_err().kind(),
            io::ErrorKind::WriteZero
        );
    }
}
