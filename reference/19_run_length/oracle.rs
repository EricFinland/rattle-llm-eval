// The contract of tasks/19_run_length, written again by hand in Rust.
type In = Vec<u8>;
type Out = Vec<(u8, u32)>;
fn input(r: &mut Rng) -> In {
    let values = 1 + r.below(3);
    (0..r.below(9)).map(|_| r.below(values) as u8).collect()
}
fn holds(x: &In, y: &Out) -> bool {
    let decoded: Vec<u8> = y.iter().flat_map(|&(b, n)| std::iter::repeat(b).take((n as usize).min(99))).collect();
    decoded == *x && y.iter().all(|r| 0 < r.1) && y.windows(2).all(|w| w[0].0 != w[1].0)
}
macro_rules! call { ($m:ident, $x:ident) => { $m::run_length(&$x) } }
