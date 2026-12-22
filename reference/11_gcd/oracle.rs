// The contract of tasks/11_gcd, written again by hand in Rust.
type In = (u64, u64);
type Out = u64;
fn input(r: &mut Rng) -> In {
    let k = r.below(7);
    (r.below(60) * k, r.below(60) * k)
}
fn holds(x: &In, y: &Out) -> bool {
    let divides = |d: u64, n: u64| if d == 0 { n == 0 } else { n % d == 0 };
    divides(*y, x.0) && divides(*y, x.1) && (0..=360).all(|c| !(divides(c, x.0) && divides(c, x.1)) || divides(c, *y))
}
macro_rules! call { ($m:ident, $x:ident) => { $m::gcd($x.0, $x.1) } }
