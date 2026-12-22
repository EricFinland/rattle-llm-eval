// The contract of tasks/02_clamp, written again by hand in Rust.
type In = (i32, i32, i32);
type Out = i32;
fn input(r: &mut Rng) -> In {
    let (x, a, b) = (r.word() as i32, r.word() as i32, r.word() as i32);
    (x, a.min(b), a.max(b))
}
fn holds(x: &In, y: &Out) -> bool {
    let &(x, lo, hi) = x;
    (!(x < lo) || *y == lo) && (!(hi < x) || *y == hi) && (!(lo <= x && x <= hi) || *y == x)
}
macro_rules! call { ($m:ident, $x:ident) => { $m::clamp($x.0, $x.1, $x.2) } }
