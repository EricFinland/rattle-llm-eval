// The contract of tasks/04_sum, written again by hand in Rust.
type In = Vec<u32>;
type Out = u64;
fn input(r: &mut Rng) -> In {
    r.list()
}
fn holds(x: &In, y: &Out) -> bool {
    *y as u128 == total(x)
}
macro_rules! call { ($m:ident, $x:ident) => { $m::sum(&$x) } }
