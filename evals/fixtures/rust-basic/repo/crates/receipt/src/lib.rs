use money::model::Order;

pub fn line(order: &Order) -> String {
    format!("total {}", order.total())
}
