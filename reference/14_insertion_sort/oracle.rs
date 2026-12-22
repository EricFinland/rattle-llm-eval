// The contract of tasks/14_insertion_sort, written again by hand in Rust.
type In = Vec<u32>;
type Out = Vec<u32>;
fn input(r: &mut Rng) -> In {
    r.list()
}
fn holds(x: &In, y: &Out) -> bool {
    y.windows(2).all(|w| w[0] <= w[1]) && sorted(y.clone()) == sorted(x.clone())
}
macro_rules! call { ($m:ident, $x:ident) => { {
    let mut xs = $x.clone();
    $m::insertion_sort(&mut xs);
    xs
} } }
