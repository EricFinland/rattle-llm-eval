// The part of every test program that isn't about one task. It comes after the task's oracle, which gives
// `In`, `Out`, `input`, `holds` and `call!`.
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::sync::Mutex;
use std::time::Duration;

const CASES: usize = 20_000;
static CASE: AtomicUsize = AtomicUsize::new(0);
/// The shortest input that breaks the contract. It's shared, since a later input may never finish.
static WRONG: Mutex<Option<[String; 3]>> = Mutex::new(None);

struct Rng(u64);
impl Rng {
    fn case(i: usize) -> Rng {
        let mut rng = Rng((i as u64 + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1);
        for _ in 0..4 { rng.next(); }
        rng
    }
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn below(&mut self, n: u64) -> u64 { (self.next() >> 16) % n }
    /// Mixes tiny, arbitrary and nearly maximal values, so ties and overflows both turn up.
    fn word(&mut self) -> u32 {
        match self.below(4) {
            0 | 1 => self.below(5) as u32,
            2 => (self.next() >> 32) as u32,
            _ => u32::MAX - self.below(3) as u32,
        }
    }
    fn long(&mut self) -> u64 {
        match self.below(4) {
            0 => self.below(20),
            1 => u64::MAX - self.below(3),
            _ => self.next() >> self.below(64),
        }
    }
    fn list(&mut self) -> Vec<u32> {
        let (n, small) = (self.below(9), self.below(2) == 0);
        (0..n).map(|_| if small { self.below(5) as u32 } else { self.word() }).collect()
    }
}

#[allow(dead_code)]
fn sorted(mut xs: Vec<u32>) -> Vec<u32> { xs.sort(); xs }
#[allow(dead_code)]
fn total(xs: &[u32]) -> u128 { xs.iter().map(|&x| x as u128).sum() }

/// The shortest example is the easiest one to read.
fn keep(best: &mut Option<[String; 3]>, input: &In, got: String, want: &Out) {
    let input = format!("{input:?}");
    if best.as_ref().map_or(true, |b| input.len() < b[0].len()) {
        *best = Some([input, got, format!("{want:?}")]);
    }
}

fn say(kind: &str, example: Option<[String; 3]>) -> ! {
    let [a, b, c] = example.unwrap_or_default();
    println!("{kind}\t{a}\t{b}\t{c}");
    std::process::exit(0)
}

fn work() {
    let mut other = None;
    for i in 0..CASES {
        CASE.store(i, Relaxed);
        let x = input(&mut Rng::case(i));
        let want: Out = call!(reference, x);
        match catch_unwind(AssertUnwindSafe(|| -> Out { call!(answer, x) })) {
            Err(_) => keep(&mut WRONG.lock().unwrap(), &x, "a panic".into(), &want),
            Ok(got) if !holds(&x, &got) => keep(&mut WRONG.lock().unwrap(), &x, format!("{got:?}"), &want),
            Ok(got) if got != want => keep(&mut other, &x, format!("{got:?}"), &want),
            Ok(_) => {}
        }
    }
    let wrong = WRONG.lock().unwrap().take();
    if wrong.is_some() { say("wrong", wrong) }
    if other.is_some() { say("differs", other) }
    say("same", None)
}

fn main() {
    std::panic::set_hook(Box::new(|_| {}));
    std::thread::Builder::new().stack_size(64 << 20).spawn(work).unwrap();
    // One input takes the references microseconds. An answer that needs a second and a half may be stuck or just
    // slow. A test can't tell, and a contract says nothing about speed, so this isn't called wrong.
    let (mut last, mut waits) = (usize::MAX, 0);
    loop {
        std::thread::sleep(Duration::from_millis(100));
        let now = CASE.load(Relaxed);
        waits = if now == last { waits + 1 } else { 0 };
        last = now;
        if waits >= 15 {
            let wrong = WRONG.lock().unwrap().take();
            if wrong.is_some() { say("wrong", wrong) }
            let x = input(&mut Rng::case(now));
            let want: Out = call!(reference, x);
            say("slow", Some([format!("{x:?}"), "no answer within 1.5 seconds".into(), format!("{want:?}")]));
        }
    }
}
