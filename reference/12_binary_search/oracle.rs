// The contract of tasks/12_binary_search, written again by hand in Rust.
type In = (Vec<u32>, u32);
type Out = Option<usize>;
fn input(r: &mut Rng) -> In {
    (sorted(r.list()), r.word())
}
fn holds(x: &In, y: &Out) -> bool {
    match y {
        Some(i) => x.0.get(*i) == Some(&x.1),
        None => !x.0.contains(&x.1),
    }
}
macro_rules! call { ($m:ident, $x:ident) => { $m::binary_search(&$x.0, $x.1) } }
