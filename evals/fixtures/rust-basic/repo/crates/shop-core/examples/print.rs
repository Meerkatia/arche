use shop_core::Order;

fn main() {
    println!("{}", Order::new(2.0).total());
}
