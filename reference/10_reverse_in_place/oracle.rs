// The contract of tasks/10_reverse_in_place, written again by hand in Rust.
type In = Vec<u32>;
type Out = Vec<u32>;
fn input(r: &mut Rng) -> In {
    r.list()
}
fn holds(x: &In, y: &Out) -> bool {
    y.len() == x.len() && (0..x.len()).all(|i| y[i] == x[x.len() - 1 - i])
}
macro_rules! call { ($m:ident, $x:ident) => { {
    let mut xs = $x.clone();
    $m::reverse_in_place(&mut xs);
    xs
} } }
