mod ids;
pub mod status;

pub use ids::OrderId;
use status::Status;

pub struct Order {
    pub status: Status,
    amount: f64,
}

impl Order {
    pub fn new(amount: f64) -> Self {
        Order { status: Status::Open, amount }
    }

    pub fn total(&self) -> f64 {
        crate::round_cents!(self.amount)
    }
}
