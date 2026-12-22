// The contract of tasks/18_max_subarray, written again by hand in Rust.
type In = Vec<i32>;
type Out = i64;
fn input(r: &mut Rng) -> In {
    let small = r.below(2) == 0;
    (0..r.below(8)).map(|_| if small { r.below(11) as i32 - 5 } else { r.word() as i32 }).collect()
}
fn holds(x: &In, y: &Out) -> bool {
    let sum = |i: usize, j: usize| x[i..j].iter().map(|&e| e as i64).sum::<i64>();
    let mut runs = (0..=x.len()).flat_map(|i| (i..=x.len()).map(move |j| (i, j)));
    runs.clone().all(|(i, j)| sum(i, j) <= *y) && runs.any(|(i, j)| sum(i, j) == *y)
}
macro_rules! call { ($m:ident, $x:ident) => { $m::max_subarray(&$x) } }
