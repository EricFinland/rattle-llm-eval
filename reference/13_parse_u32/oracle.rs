// The contract of tasks/13_parse_u32, written again by hand in Rust.
type In = Text;
type Out = Option<u32>;
struct Text(Vec<u8>);
impl std::fmt::Debug for Text {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result { write!(f, "{:?}", String::from_utf8_lossy(&self.0)) }
}
fn input(r: &mut Rng) -> In {
    let mut text = match r.below(3) {
        0 => (4_294_967_290 + r.below(12)).to_string().into_bytes(),
        1 => r.below(1 << 36).to_string().into_bytes(),
        _ => (0..r.below(5)).map(|_| b"0123456789/:+- "[r.below(15) as usize]).collect(),
    };
    if r.below(8) == 0 { text.insert(0, b'0'); }
    Text(text)
}
fn holds(x: &In, y: &Out) -> bool {
    let digits = !x.0.is_empty() && x.0.iter().all(|c| c.is_ascii_digit());
    let value = if digits { std::str::from_utf8(&x.0).unwrap().parse::<u64>().ok().filter(|&n| n < 1 << 32) } else { None };
    y.map(u64::from) == value
}
macro_rules! call { ($m:ident, $x:ident) => { $m::parse_u32(&$x.0) } }
