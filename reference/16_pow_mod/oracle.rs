// The contract of tasks/16_pow_mod, written again by hand in Rust.
type In = (u64, u64, u64);
type Out = u64;
fn input(r: &mut Rng) -> In {
    let m = match r.below(3) { 0 => 1 + r.below(12), 1 => (1 << 32) - r.below(3), _ => 1 + r.below(1 << 32) };
    (r.long(), r.below(40), m)
}
fn holds(x: &In, y: &Out) -> bool {
    let m = x.2 as u128;
    *y as u128 == (0..x.1).fold(1 % m, |p, _| p * (x.0 as u128 % m) % m)
}
macro_rules! call { ($m:ident, $x:ident) => { $m::pow_mod($x.0, $x.1, $x.2) } }
