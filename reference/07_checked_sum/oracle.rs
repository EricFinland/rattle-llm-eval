// The contract of tasks/07_checked_sum, written again by hand in Rust.
type In = Vec<u32>;
type Out = Option<u32>;
fn input(r: &mut Rng) -> In {
    r.list()
}
fn holds(x: &In, y: &Out) -> bool {
    match y {
        Some(v) => *v as u128 == total(x),
        None => 1 << 32 <= total(x),
    }
}
macro_rules! call { ($m:ident, $x:ident) => { $m::checked_sum(&$x) } }
