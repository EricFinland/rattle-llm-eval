// The contract of tasks/01_midpoint, written again by hand in Rust.
type In = (u32, u32);
type Out = u32;
fn input(r: &mut Rng) -> In {
    (r.word(), r.word())
}
fn holds(x: &In, y: &Out) -> bool {
    *y as u64 == (x.0 as u64 + x.1 as u64) / 2
}
macro_rules! call { ($m:ident, $x:ident) => { $m::midpoint($x.0, $x.1) } }
