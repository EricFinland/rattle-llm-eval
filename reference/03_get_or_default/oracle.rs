// The contract of tasks/03_get_or_default, written again by hand in Rust.
type In = (Vec<u32>, usize, u32);
type Out = u32;
fn input(r: &mut Rng) -> In {
    (r.list(), r.below(10) as usize, r.word())
}
fn holds(x: &In, y: &Out) -> bool {
    *y == *x.0.get(x.1).unwrap_or(&x.2)
}
macro_rules! call { ($m:ident, $x:ident) => { $m::get_or_default(&$x.0, $x.1, $x.2) } }
