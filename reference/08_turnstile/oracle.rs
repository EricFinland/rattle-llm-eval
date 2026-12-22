// The contract of tasks/08_turnstile, written again by hand in Rust.
type In = (&'static str, Vec<&'static str>);
type Out = &'static str;
fn input(r: &mut Rng) -> In {
    let start = ["Locked", "Unlocked", "Alarm"][r.below(3) as usize];
    (start, (0..r.below(9)).map(|_| ["Coin", "Push"][r.below(2) as usize]).collect())
}
fn holds(x: &In, y: &Out) -> bool {
    *y == x.1.iter().fold(x.0, |s, &e| match (s, e) {
        ("Locked", "Coin") | ("Unlocked", "Coin") => "Unlocked",
        ("Unlocked", _) => "Locked",
        _ => "Alarm",
    })
}
macro_rules! call { ($m:ident, $x:ident) => { {
    let start = match $x.0 { "Locked" => $m::State::Locked, "Unlocked" => $m::State::Unlocked, _ => $m::State::Alarm };
    let events: Vec<$m::Event> = $x.1.iter().map(|&e| if e == "Coin" { $m::Event::Coin } else { $m::Event::Push }).collect();
    match $m::turnstile(start, &events) { $m::State::Locked => "Locked", $m::State::Unlocked => "Unlocked", $m::State::Alarm => "Alarm" }
} } }
