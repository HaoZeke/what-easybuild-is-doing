//! Browser scoring for the EasyBuild book.
//! Adapted from Vangrail v0.4.0, ext/vangrail_native/src/lib.rs (MIT).
//! The matching notice is in source/_static/vangrail-LICENSE.txt.

use std::cell::RefCell;
use std::collections::BTreeMap;

const FNV_OFFSET: u32 = 2_166_136_261;
const FNV_PRIME: u32 = 16_777_619;

fn fnv1a(bytes: &[u8]) -> u32 {
    fnv1a_from(FNV_OFFSET, bytes)
}

fn fnv1a_from(mut hash: u32, bytes: &[u8]) -> u32 {
    for byte in bytes {
        hash ^= u32::from(*byte);
        hash = hash.wrapping_mul(FNV_PRIME);
    }
    hash
}

// One scratch area per instance. A call replaces the input of the last call.
// The browser writes bytes only between reserve and the corresponding query.
thread_local! {
    static INPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
}

#[unsafe(no_mangle)]
pub extern "C" fn reserve(len: usize) -> *mut u8 {
    INPUT.with_borrow_mut(|input| {
        input.resize(len, 0);
        input.as_mut_ptr()
    })
}

#[unsafe(no_mangle)]
pub extern "C" fn bucket(buckets: usize) -> usize {
    if buckets == 0 {
        return 0;
    }
    INPUT.with_borrow(|input| fnv1a(input) as usize % buckets)
}

fn read_u32(bytes: &mut &[u8]) -> Option<usize> {
    let (prefix, rest) = bytes.split_at_checked(4)?;
    *bytes = rest;
    Some(u32::from_le_bytes(prefix.try_into().ok()?) as usize)
}

// The input holds little-endian doubles, then the number of words and
// length-prefixed UTF-8 words, then the normalised string.
fn evaluate(input: &[u8], bias: f64, buckets: usize, stride: usize) -> Option<f64> {
    if buckets == 0 || stride == 0 {
        return None;
    }
    let (weights, mut rest) = input.split_at_checked(buckets.checked_mul(8)?)?;
    let count = read_u32(&mut rest)?;
    let mut words = Vec::new();
    for _ in 0..count {
        let length = read_u32(&mut rest)?;
        let (word, remaining) = rest.split_at_checked(length)?;
        words.push(std::str::from_utf8(word).ok()?);
        rest = remaining;
    }
    let normalised = std::str::from_utf8(rest).ok()?;
    let mut acc = BTreeMap::<usize, f64>::new();
    let mut word_counts = BTreeMap::<&str, u8>::new();
    for &word in &words {
        let count = word_counts.entry(word).or_default();
        if *count < 3 {
            *count += 1;
            add_bucket(&mut acc, fnv1a(word.as_bytes()) as usize % buckets);
        }
    }
    let mut pair_counts = BTreeMap::<(&str, &str), u8>::new();
    for pair in words.windows(2) {
        let key = (pair[0], pair[1]);
        let count = pair_counts.entry(key).or_default();
        if *count < 3 {
            *count += 1;
            add_bucket(&mut acc, pair_bucket(key.0, key.1, buckets));
        }
    }
    let chars: Vec<char> = normalised.chars().collect();
    if chars.len() > 4 {
        let mut gram_counts = BTreeMap::<[char; 4], u8>::new();
        for window in chars.windows(4).step_by(stride) {
            let gram = [window[0], window[1], window[2], window[3]];
            let count = gram_counts.entry(gram).or_default();
            if *count < 3 {
                *count += 1;
                add_bucket(&mut acc, character_bucket(gram, buckets));
            }
        }
    }
    let mut score = bias;
    for (index, value) in acc {
        let offset = 8 * index;
        let bytes = weights[offset..offset + 8].try_into().ok()?;
        score += f64::from_le_bytes(bytes) * value;
    }
    Some(score)
}

#[unsafe(no_mangle)]
pub extern "C" fn score(bias: f64, buckets: usize, stride: usize) -> f64 {
    INPUT.with_borrow(|data| evaluate(data, bias, buckets, stride).unwrap_or(f64::NAN))
}

fn add_bucket(acc: &mut BTreeMap<usize, f64>, index: usize) {
    *acc.entry(index).or_insert(0.0) += 1.0;
}

fn pair_bucket(left: &str, right: &str, buckets: usize) -> usize {
    let hash = fnv1a_from(FNV_OFFSET, left.as_bytes());
    let hash = fnv1a_from(hash, b" ");
    fnv1a_from(hash, right.as_bytes()) as usize % buckets
}

fn character_bucket(gram: [char; 4], buckets: usize) -> usize {
    let mut hash = fnv1a_from(FNV_OFFSET, b"c:");
    let mut buffer = [0_u8; 4];
    for character in gram {
        hash = fnv1a_from(hash, character.encode_utf8(&mut buffer).as_bytes());
    }
    hash as usize % buckets
}
