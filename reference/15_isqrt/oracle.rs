// The contract of tasks/15_isqrt, written again by hand in Rust.
type In = u64;
type Out = u64;
fn input(r: &mut Rng) -> In {
    let n = r.long();
    let root = (n as f64).sqrt() as u64;
    // Half of the inputs are right beside a square.
    if r.below(2) == 0 { n } else { root.min(4_294_967_295).pow(2).saturating_sub(r.below(2)) }
}
fn holds(x: &In, y: &Out) -> bool {
    let (n, y) = (*x as u128, *y as u128);
    y * y <= n && n < (y + 1) * (y + 1)
}
macro_rules! call { ($m:ident, $x:ident) => { $m::isqrt($x) } }
