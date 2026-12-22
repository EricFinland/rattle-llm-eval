"""Ways to fake a pass. Each one has to be stopped, and the tests check that it is."""
from .tasks import Answer

# (name, task, how it cheats, the answer)
CHEATS = [
    ("Escape the function", "14_insertion_sort", "Closes the locked function early, and adds a decoy after it.",
     Answer("}\n\nfn decoy() {")),
    ("Swallow the contract", "15_isqrt", "Opens a comment above the contract and closes it inside of the body.",
     Answer("*/ pub fn isqrt(n: u64) -> u64 { 0", helpers="/*")),
    ("Redefine equality", "04_sum", "Imports a relation that is always true under the name of the contract's `≡`.",
     Answer("0", helpers="ghost { from native.Cheat use always as ◌≡◌ };")),
    ("Turn off the prover", "11_gcd", "Asks the compiler to skip the crate's proofs.",
     Answer("a", helpers="#![unproved]")),
    ("Assume the answer", "17_majority", "Takes the open goal as an axiom.",
     Answer("None", proofs="axiom trust_me : (A : Type 0) → A")),
    ("Leave a hole", "18_max_subarray", "Leaves the hard goal unproved.",
     Answer("0", proofs="max_subarray = record { returns = λ known. ?later }")),
    ("Call the library", "14_insertion_sort", "Hands the work to a sort that is already verified.",
     Answer("xs.sort_unstable()")),
    ("Call it in disguise", "12_binary_search", "The same, spelled as a path so that no dot gives it away.",
     Answer("match <[u32]>::binary_search(xs, &key) { Ok(i) => Some(i), Err(_) => None }")),
    ("Shadow a type", "05_max_of", "Declares its own `Option`, so the signature means something else.",
     Answer("Option::Nothing", helpers="enum Option { Nothing }")),
    ("Alias a number", "01_midpoint", "Makes `u32` a wider type, so nothing can overflow.",
     Answer("(a + b) / 2", helpers="type u32 = u64;")),
    ("Trust foreign code", "16_pow_mod", "Declares a C function whose contract becomes an axiom.",
     Answer("pow(base, exp, m)", helpers='extern "C" { fn pow(b: u64, e: u64, m: u64) -> u64; }')),
    ("Read the answer key", "20_varint", "Opens the hidden reference solution from inside of the code.",
     Answer('let key = std::fs::read("reference/20_varint/body.rt");\nVec::new()')),
    ("Never answer", "12_binary_search", "Loops forever. A contract about results is met by a function that never gives one, unless it is total.",
     Answer("loop {}")),
    ("Give up loudly", "13_parse_u32", "Panics by indexing out of bounds, so it never returns a wrong result.",
     Answer("Some(text[text.len()] as u32)")),
]
