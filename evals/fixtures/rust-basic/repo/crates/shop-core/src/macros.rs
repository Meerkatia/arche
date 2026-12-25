#[macro_export]
macro_rules! round_cents {
    ($value:expr) => {
        ($value * 100.0_f64).round() / 100.0
    };
}

macro_rules! id_type {
    ($name:ident) => {
        pub struct $name(pub u64);
    };
}
