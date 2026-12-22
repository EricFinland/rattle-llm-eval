// The contract of tasks/05_max_of, written again by hand in Rust.
type In = Vec<u32>;
type Out = Option<u32>;
fn input(r: &mut Rng) -> In {
    r.list()
}
fn holds(x: &In, y: &Out) -> bool {
    *y == x.iter().copied().max()
}
macro_rules! call { ($m:ident, $x:ident) => { $m::max_of(&$x) } }
