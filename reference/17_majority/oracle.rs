// The contract of tasks/17_majority, written again by hand in Rust.
type In = Vec<u32>;
type Out = Option<u32>;
fn input(r: &mut Rng) -> In {
    let values = 1 + r.below(3);
    (0..r.below(9)).map(|_| r.below(values) as u32).collect()
}
fn holds(x: &In, y: &Out) -> bool {
    let wins = |v: u32| x.len() < 2 * x.iter().filter(|&&e| e == v).count();
    match y {
        Some(v) => wins(*v),
        None => !x.iter().any(|&v| wins(v)),
    }
}
macro_rules! call { ($m:ident, $x:ident) => { $m::majority(&$x) } }
