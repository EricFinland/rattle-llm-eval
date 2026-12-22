// The contract of tasks/20_varint, written again by hand in Rust.
type In = u64;
type Out = Vec<u8>;
fn input(r: &mut Rng) -> In {
    if r.below(2) == 0 { return r.long(); }
    // Half of the inputs are right beside a power of 128.
    (1u64 << (7 * r.below(10))) - 1 + r.below(3)
}
fn holds(x: &In, y: &Out) -> bool {
    if y.is_empty() || 10 < y.len() { return false; }
    let value = y.iter().rev().fold(0u128, |v, &b| v * 128 + b as u128 % 128);
    let framed = y.iter().enumerate().all(|(i, &b)| (b < 128) == (i + 1 == y.len()));
    value == *x as u128 && framed && (y.len() == 1 || 1u128 << (7 * (y.len() - 1)) <= *x as u128)
}
macro_rules! call { ($m:ident, $x:ident) => { $m::varint($x) } }
