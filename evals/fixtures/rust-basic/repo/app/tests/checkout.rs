use shop_core::model::Order;

#[test]
fn totals() {
    assert_eq!(Order::new(1.0).total(), 1.0);
}
