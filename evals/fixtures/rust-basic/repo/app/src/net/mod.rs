#[cfg(unix)]
mod unix;

use shop_core::model::{status::Status, Order};

pub fn send<'a>(order: &'a Order) -> &'a str {
    let quote = '"';
    #[cfg(unix)]
    let _ = (unix::socket(), quote);
    match order.status {
        Status::Open => "open",
        Status::Paid => crate::routes::HOME,
    }
}
