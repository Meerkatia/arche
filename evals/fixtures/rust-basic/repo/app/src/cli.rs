pub mod options;

pub use self::options::Options;

pub fn parse() -> Options {
    Options { amount: 12.345 }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses() {
        assert!(parse().amount > super::options::MINIMUM);
    }
}
