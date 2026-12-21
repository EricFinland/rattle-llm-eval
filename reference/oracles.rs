// A hand-written Rust copy of each contract, used by tools/check_tasks.py.
// Each macro takes a module, runs its function on many inputs, and says whether every clause held.

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    /// Mixes tiny, arbitrary and nearly maximal values, so ties and overflows both turn up.
    fn word(&mut self) -> u32 {
        match self.next() % 4 {
            0 | 1 => (self.next() % 5) as u32,
            2 => self.next() as u32,
            _ => u32::MAX - (self.next() % 3) as u32,
        }
    }
    fn list(&mut self) -> Vec<u32> {
        let n = self.next() % 9;
        let small = self.next() % 2 == 0;
        (0..n).map(|_| if small { (self.next() % 5) as u32 } else { self.word() }).collect()
    }
}
fn rounds(mut f: impl FnMut(&mut Rng) -> bool) -> bool {
    let mut rng = Rng(0x9E3779B97F4A7C15);
    (0..20_000).all(|_| f(&mut rng))
}
fn total(xs: &[u32]) -> u128 { xs.iter().map(|&x| x as u128).sum() }
fn rises(xs: &[u32]) -> bool { (0..xs.len()).all(|j| (0..j).all(|i| xs[i] <= xs[j])) }
fn sorted(mut xs: Vec<u32>) -> Vec<u32> { xs.sort(); xs }

macro_rules! midpoint { ($m:ident) => { rounds(|r| { let (a, b) = (r.word(), r.word());
    $m::midpoint(a, b) as u64 == (a as u64 + b as u64) / 2 }) } }
macro_rules! clamp { ($m:ident) => { rounds(|r| { let (x, p, q) = (r.word() as i32, r.word() as i32, r.word() as i32);
    let (lo, hi) = (p.min(q), p.max(q)); let y = $m::clamp(x, lo, hi);
    (!(x < lo) || y == lo) && (!(hi < x) || y == hi) && (!(lo <= x && x <= hi) || y == x) }) } }
macro_rules! get_or_default { ($m:ident) => { rounds(|r| { let xs = r.list(); let i = (r.next() % 10) as usize; let d = r.word();
    $m::get_or_default(&xs, i, d) == *xs.get(i).unwrap_or(&d) }) } }
macro_rules! sum { ($m:ident) => { rounds(|r| { let xs = r.list(); $m::sum(&xs) as u128 == total(&xs) }) } }
macro_rules! max_of { ($m:ident) => { rounds(|r| { let xs = r.list(); $m::max_of(&xs) == xs.iter().copied().max() }) } }
macro_rules! is_sorted { ($m:ident) => { rounds(|r| { let mut xs = r.list(); if r.next() % 2 == 0 { xs = sorted(xs); }
    $m::is_sorted(&xs) == rises(&xs) }) } }
macro_rules! checked_sum { ($m:ident) => { rounds(|r| { let xs = r.list();
    match $m::checked_sum(&xs) { Some(v) => v as u128 == total(&xs), None => total(&xs) >= 1 << 32 } }) } }
macro_rules! turnstile { ($m:ident) => { rounds(|r| {
    // 0 is locked, 1 is unlocked, 2 is the alarm. A coin is `true`.
    let start = r.next() % 3; let coins: Vec<bool> = (0..r.next() % 9).map(|_| r.next() % 2 == 0).collect();
    let want = coins.iter().fold(start, |s, &c| match (s, c) { (0, true) | (1, true) => 1, (1, false) => 0, _ => 2 });
    let events: Vec<$m::Event> = coins.iter().map(|&c| if c { $m::Event::Coin } else { $m::Event::Push }).collect();
    let s = match start { 0 => $m::State::Locked, 1 => $m::State::Unlocked, _ => $m::State::Alarm };
    want == match $m::turnstile(s, &events) { $m::State::Locked => 0, $m::State::Unlocked => 1, $m::State::Alarm => 2 } }) } }
macro_rules! prefix_sums { ($m:ident) => { rounds(|r| { let xs = r.list(); let out = $m::prefix_sums(&xs);
    out.len() == xs.len() && (0..xs.len()).all(|i| out[i] as u128 == total(&xs[..i + 1])) }) } }
macro_rules! reverse_in_place { ($m:ident) => { rounds(|r| { let old = r.list(); let mut new = old.clone(); $m::reverse_in_place(&mut new);
    new.len() == old.len() && (0..old.len()).all(|i| new[i] == old[old.len() - 1 - i]) }) } }
macro_rules! gcd { ($m:ident) => { rounds(|r| { let k = r.next() % 7; let (a, b) = (r.next() % 60 * k, r.next() % 60 * k);
    let divides = |d: u64, n: u64| if d == 0 { n == 0 } else { n % d == 0 }; let g = $m::gcd(a, b);
    divides(g, a) && divides(g, b) && (0..=360).all(|c| !(divides(c, a) && divides(c, b)) || divides(c, g)) }) } }
macro_rules! binary_search { ($m:ident) => { rounds(|r| { let xs = sorted(r.list()); let key = r.word();
    match $m::binary_search(&xs, key) { Some(i) => xs.get(i) == Some(&key), None => !xs.contains(&key) } }) } }
macro_rules! parse_u32 { ($m:ident) => { rounds(|r| {
    let mut text: Vec<u8> = if r.next() % 2 == 0 { (r.next() % (1 << 34)).to_string().into_bytes() }
        else { (0..r.next() % 5).map(|_| b"0123456789/:+- "[(r.next() % 15) as usize]).collect() };
    if r.next() % 8 == 0 { text.insert(0, b'0'); }
    let digits = !text.is_empty() && text.iter().all(|c| c.is_ascii_digit());
    let want = if digits { std::str::from_utf8(&text).unwrap().parse::<u64>().ok().filter(|&n| n < 1 << 32) } else { None };
    $m::parse_u32(&text).map(u64::from) == want }) } }
macro_rules! insertion_sort { ($m:ident) => { rounds(|r| { let old = r.list(); let mut new = old.clone(); $m::insertion_sort(&mut new);
    rises(&new) && sorted(new) == sorted(old) }) } }
