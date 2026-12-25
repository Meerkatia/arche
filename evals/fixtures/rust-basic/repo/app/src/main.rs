mod cli;
mod net;
#[path = "generated/routes.rs"]
mod routes;

use shop_core::{
    model::Order,
    round_cents,
};
use std::process::ExitCode;

fn main() -> ExitCode {
    let options = cli::parse();
    let order = Order::new(round_cents!(options.amount));
    // use crate::cli::NotAnImport; is a comment
    println!("mod fake; {} {}", routes::HOME, net::send(&order));
    ExitCode::SUCCESS
}
