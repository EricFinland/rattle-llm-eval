// The contract of tasks/06_is_sorted, written again by hand in Rust.
type In = Vec<u32>;
type Out = bool;
fn input(r: &mut Rng) -> In {
    let xs = r.list();
    if r.below(2) == 0 { sorted(xs) } else { xs }
}
fn holds(x: &In, y: &Out) -> bool {
    *y == x.windows(2).all(|w| w[0] <= w[1])
}
macro_rules! call { ($m:ident, $x:ident) => { $m::is_sorted(&$x) } }
