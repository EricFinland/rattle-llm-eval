// The contract of tasks/09_prefix_sums, written again by hand in Rust.
type In = Vec<u32>;
type Out = Vec<u64>;
fn input(r: &mut Rng) -> In {
    r.list()
}
fn holds(x: &In, y: &Out) -> bool {
    y.len() == x.len() && (0..x.len()).all(|i| y[i] as u128 == total(&x[..i + 1]))
}
macro_rules! call { ($m:ident, $x:ident) => { $m::prefix_sums(&$x) } }
